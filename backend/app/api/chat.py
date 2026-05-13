import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.core.database import get_database, CHAT_SESSIONS_COLLECTION, DOCUMENTS_COLLECTION
from app.core.security import get_current_user
from app.core.dependencies import get_llm_service
from app.models.chat import ChatRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["chat"])


async def _sse_generator(doc_id: str, question: str, session_id: Optional[str], llm_service, db, user_id: str):
    full_answer = ""
    sources = []
    try:
        async for raw in llm_service.ask_question(doc_id, question, session_id):
            data = json.loads(raw)
            if data["type"] == "token":
                full_answer += data["content"]
                yield f"data: {raw}\n\n"
            elif data["type"] == "done":
                sources = data.get("sources", [])
                yield f"data: {raw}\n\n"
    except Exception as e:
        logger.error(f"SSE error: {e}")
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
    finally:
        yield "data: [DONE]\n\n"

    # Persist to session
    if db and full_answer:
        try:
            from bson import ObjectId
            session_filter = {}
            if session_id and ObjectId.is_valid(session_id):
                session_filter = {"_id": ObjectId(session_id), "user_id": user_id}
            else:
                session_filter = None

            messages_to_add = [
                {"role": "user", "content": question, "timestamp": datetime.utcnow()},
                {"role": "assistant", "content": full_answer, "timestamp": datetime.utcnow()},
            ]

            if session_filter:
                await db[CHAT_SESSIONS_COLLECTION].update_one(
                    session_filter,
                    {"$push": {"messages": {"$each": messages_to_add}}},
                )
            else:
                await db[CHAT_SESSIONS_COLLECTION].insert_one({
                    "user_id": user_id,
                    "document_id": doc_id,
                    "messages": messages_to_add,
                    "created_at": datetime.utcnow(),
                })
        except Exception as e:
            logger.error(f"Failed to save chat session: {e}")


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
    llm_service=Depends(get_llm_service),
):
    user_id = str(current_user["_id"])

    # Verify document belongs to user
    from bson import ObjectId
    if not ObjectId.is_valid(request.document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    doc = await db[DOCUMENTS_COLLECTION].find_one(
        {"_id": ObjectId(request.document_id), "user_id": user_id}
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.get("status") != "ready":
        raise HTTPException(status_code=409, detail="Document is still processing")

    generator = _sse_generator(
        request.document_id, request.message, request.session_id,
        llm_service, db, user_id,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/chat/message")
async def chat_message(
    request: ChatRequest,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
    llm_service=Depends(get_llm_service),
):
    user_id = str(current_user["_id"])
    full_answer = ""
    sources = []
    async for raw in llm_service.ask_question(request.document_id, request.message, request.session_id):
        data = json.loads(raw)
        if data["type"] == "token":
            full_answer += data["content"]
        elif data["type"] == "done":
            sources = data.get("sources", [])

    if db and full_answer:
        try:
            from bson import ObjectId
            messages_to_add = [
                {"role": "user", "content": request.message, "timestamp": datetime.utcnow()},
                {"role": "assistant", "content": full_answer, "timestamp": datetime.utcnow()},
            ]
            if request.session_id and ObjectId.is_valid(request.session_id):
                await db[CHAT_SESSIONS_COLLECTION].update_one(
                    {"_id": ObjectId(request.session_id), "user_id": user_id},
                    {"$push": {"messages": {"$each": messages_to_add}}},
                )
            else:
                await db[CHAT_SESSIONS_COLLECTION].insert_one({
                    "user_id": user_id,
                    "document_id": request.document_id,
                    "messages": messages_to_add,
                    "created_at": datetime.utcnow(),
                })
        except Exception as e:
            logger.error(f"Failed to save chat session: {e}")

    return {"answer": full_answer, "sources": sources}


@router.get("/chat/sessions")
async def list_sessions(current_user=Depends(get_current_user), db=Depends(get_database)):
    user_id = str(current_user["_id"])
    sessions = []
    async for s in db[CHAT_SESSIONS_COLLECTION].find({"user_id": user_id}).sort("created_at", -1):
        s["id"] = str(s.pop("_id"))
        s.pop("messages", None)
        sessions.append(s)
    return sessions


@router.get("/chat/sessions/{session_id}")
async def get_session(session_id: str, current_user=Depends(get_current_user), db=Depends(get_database)):
    from bson import ObjectId
    if not ObjectId.is_valid(session_id):
        raise HTTPException(status_code=400, detail="Invalid session ID")
    s = await db[CHAT_SESSIONS_COLLECTION].find_one(
        {"_id": ObjectId(session_id), "user_id": str(current_user["_id"])}
    )
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")
    s["id"] = str(s.pop("_id"))
    return s


@router.delete("/chat/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str, current_user=Depends(get_current_user), db=Depends(get_database)):
    from bson import ObjectId
    if not ObjectId.is_valid(session_id):
        raise HTTPException(status_code=400, detail="Invalid session ID")
    result = await db[CHAT_SESSIONS_COLLECTION].delete_one(
        {"_id": ObjectId(session_id), "user_id": str(current_user["_id"])}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Session not found")
