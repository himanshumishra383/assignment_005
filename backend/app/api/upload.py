import asyncio
import logging
import uuid
from datetime import datetime
from pathlib import Path

import filetype
from fastapi import APIRouter, Depends, HTTPException, UploadFile, BackgroundTasks, status
from app.core.config import settings
from app.core.database import get_database, DOCUMENTS_COLLECTION
from app.core.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["upload"])

ALLOWED_EXTENSIONS = {
    "pdf": "pdf",
    "mp3": "audio", "wav": "audio", "m4a": "audio", "ogg": "audio",
    "mp4": "video", "mov": "video", "avi": "video", "mkv": "video",
}

MAX_BYTES = settings.MAX_FILE_SIZE_MB * 1024 * 1024


def detect_file_type(data: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lstrip(".").lower()
    if ext in ALLOWED_EXTENSIONS:
        return ALLOWED_EXTENSIONS[ext]
    kind = filetype.guess(data)
    if kind:
        mime = kind.mime
        if "pdf" in mime:
            return "pdf"
        if "audio" in mime:
            return "audio"
        if "video" in mime:
            return "video"
    raise HTTPException(status_code=400, detail=f"Unsupported file type: {filename}")


async def process_document(doc_id: str, file_path: str, file_type: str, db, redis):
    """Background task: extract text/transcript, embed, update status."""
    from bson import ObjectId

    async def set_progress(pct: int):
        if redis:
            await redis.setex(f"doc:{doc_id}:progress", 60, str(pct))

    try:
        await set_progress(10)

        if file_type == "pdf":
            from app.services.pdf_service import extract_text_from_pdf, chunk_text
            text = await asyncio.to_thread(extract_text_from_pdf, file_path)
            chunks = chunk_text(text)
            metadata = [
                {"document_id": doc_id, "chunk_index": i, "text": c}
                for i, c in enumerate(chunks)
            ]
        else:
            from app.services.transcription import WhisperTranscriptionService
            svc = WhisperTranscriptionService()
            transcript = await svc.transcribe_audio(file_path, doc_id, redis)
            await db["transcripts"].insert_one(transcript.model_dump())
            chunks = [seg.text for seg in transcript.segments]
            metadata = [
                {
                    "document_id": doc_id,
                    "chunk_index": i,
                    "start_time": seg.start,
                    "end_time": seg.end,
                    "text": seg.text,
                }
                for i, seg in enumerate(transcript.segments)
            ]

        await set_progress(60)

        from app.services.vector_store import VectorStoreService
        vs = VectorStoreService()
        await vs.add_document(doc_id, chunks, metadata)

        await db[DOCUMENTS_COLLECTION].update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": {"status": "ready", "chunk_count": len(chunks)}},
        )
        await set_progress(100)
        logger.info(f"Document {doc_id} processed: {len(chunks)} chunks")

    except Exception as e:
        logger.error(f"Error processing document {doc_id}: {e}")
        from bson import ObjectId as ObjId
        await db[DOCUMENTS_COLLECTION].update_one(
            {"_id": ObjId(doc_id)},
            {"$set": {"status": "error"}},
        )


@router.post("/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_file(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    current_user=Depends(get_current_user),
    db=Depends(get_database),
    redis=Depends(lambda: None),  # overridden in main.py dependency injection
):
    data = await file.read()

    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB}MB limit")

    file_type = detect_file_type(data, file.filename)
    user_id = str(current_user["_id"])

    upload_dir = Path(settings.UPLOAD_DIR) / user_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4()}_{file.filename}"
    file_path = upload_dir / safe_name
    file_path.write_bytes(data)

    doc = {
        "filename": file.filename,
        "file_type": file_type,
        "user_id": user_id,
        "upload_path": str(file_path),
        "status": "processing",
        "chunk_count": 0,
        "created_at": datetime.utcnow(),
    }
    result = await db[DOCUMENTS_COLLECTION].insert_one(doc)
    doc_id = str(result.inserted_id)

    background_tasks.add_task(process_document, doc_id, str(file_path), file_type, db, None)

    return {
        "id": doc_id,
        "filename": file.filename,
        "file_type": file_type,
        "status": "processing",
        "message": "File uploaded, processing started",
    }


@router.get("/documents")
async def list_documents(current_user=Depends(get_current_user), db=Depends(get_database)):
    user_id = str(current_user["_id"])
    cursor = db[DOCUMENTS_COLLECTION].find({"user_id": user_id}).sort("created_at", -1)
    docs = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        doc.pop("upload_path", None)
        docs.append(doc)
    return docs


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str, current_user=Depends(get_current_user), db=Depends(get_database)):
    from bson import ObjectId
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    doc = await db[DOCUMENTS_COLLECTION].find_one({"_id": ObjectId(doc_id), "user_id": str(current_user["_id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc["id"] = str(doc.pop("_id"))
    doc.pop("upload_path", None)
    return doc


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(doc_id: str, current_user=Depends(get_current_user), db=Depends(get_database)):
    from bson import ObjectId
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    result = await db[DOCUMENTS_COLLECTION].delete_one(
        {"_id": ObjectId(doc_id), "user_id": str(current_user["_id"])}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Document not found")


@router.get("/documents/{doc_id}/status")
async def get_document_status(doc_id: str, current_user=Depends(get_current_user), db=Depends(get_database)):
    from bson import ObjectId
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    doc = await db[DOCUMENTS_COLLECTION].find_one(
        {"_id": ObjectId(doc_id), "user_id": str(current_user["_id"])},
        {"status": 1},
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "doc_id": doc_id,
        "status": doc["status"],
        "progress_percent": None,
    }
