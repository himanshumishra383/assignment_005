import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.core.database import get_database, DOCUMENTS_COLLECTION
from app.core.security import get_current_user
from app.core.dependencies import get_llm_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["timestamps"])


class TimestampSearchRequest(BaseModel):
    query: str


async def _get_transcript(document_id: str, db, redis=None):
    from app.models.transcript import Transcript

    if redis:
        cached = await redis.get(f"transcript:{document_id}")
        if cached:
            return Transcript.model_validate_json(cached)

    from bson import ObjectId
    raw = await db["transcripts"].find_one({"document_id": document_id})
    if raw:
        raw.pop("_id", None)
        return Transcript.model_validate(raw)
    return None


@router.get("/timestamps/{document_id}")
async def get_timestamps(
    document_id: str,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
):
    from bson import ObjectId
    if not ObjectId.is_valid(document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")

    doc = await db[DOCUMENTS_COLLECTION].find_one(
        {"_id": ObjectId(document_id), "user_id": str(current_user["_id"])}
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    transcript = await _get_transcript(document_id, db)
    if not transcript:
        raise HTTPException(status_code=404, detail="No transcript available for this document")

    return {
        "document_id": document_id,
        "segments": [s.model_dump() for s in transcript.segments],
        "duration_seconds": transcript.duration_seconds,
    }


@router.post("/timestamps/{document_id}/search")
async def search_timestamps(
    document_id: str,
    body: TimestampSearchRequest,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
    llm_service=Depends(get_llm_service),
):
    from bson import ObjectId
    if not ObjectId.is_valid(document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")

    transcript = await _get_transcript(document_id, db)
    if not transcript:
        raise HTTPException(status_code=404, detail="No transcript available")

    matches = await llm_service.find_timestamps_for_answer(body.query, transcript)
    return {"query": body.query, "matches": matches}


@router.get("/timestamps/{document_id}/topics")
async def get_topics(
    document_id: str,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
):
    transcript = await _get_transcript(document_id, db)
    if not transcript:
        raise HTTPException(status_code=404, detail="No transcript available")

    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        from app.core.config import settings
        import json

        llm = ChatOpenAI(model="gpt-4o", temperature=0, api_key=settings.OPENAI_API_KEY)
        excerpt = transcript.full_text[:4000]
        resp = await llm.ainvoke([
            HumanMessage(content=(
                f"Extract main topics from this transcript. "
                f"Return JSON array: [{{'name': str, 'keywords': [str]}}]\n\n{excerpt}"
            ))
        ])
        content = resp.content.strip()
        if content.startswith("["):
            topics = json.loads(content)
        else:
            topics = []
    except Exception as e:
        logger.warning(f"Topic extraction failed: {e}")
        topics = []

    return {"document_id": document_id, "topics": topics}
