import logging
from fastapi import APIRouter, Depends, HTTPException
from app.core.database import get_database, DOCUMENTS_COLLECTION
from app.core.security import get_current_user
from app.core.dependencies import get_llm_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["summarize"])


@router.get("/summarize/{document_id}")
async def summarize_document(
    document_id: str,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
    llm_service=Depends(get_llm_service),
):
    from bson import ObjectId
    if not ObjectId.is_valid(document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")

    doc = await db[DOCUMENTS_COLLECTION].find_one(
        {"_id": ObjectId(document_id), "user_id": str(current_user["_id"])}
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.get("status") != "ready":
        raise HTTPException(status_code=409, detail="Document is still processing")

    summary = await llm_service.summarize_document(document_id)

    # Extract key topics via a simple LLM call
    key_topics = []
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        from app.core.config import settings
        llm = ChatOpenAI(model="gpt-4o", temperature=0, api_key=settings.OPENAI_API_KEY)
        resp = await llm.ainvoke([
            HumanMessage(content=f"List 5 key topics from this summary as a JSON array of strings:\n\n{summary[:2000]}")
        ])
        import json
        content = resp.content.strip()
        if content.startswith("["):
            key_topics = json.loads(content)
    except Exception as e:
        logger.warning(f"Could not extract key topics: {e}")

    return {
        "document_id": document_id,
        "summary": summary,
        "key_topics": key_topics,
        "word_count": len(summary.split()),
    }
