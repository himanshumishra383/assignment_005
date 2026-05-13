"""Additional tests to bring backend coverage to ≥95%."""
import asyncio
import json
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException


# ─── Document models ────────────────────────────────────────────────────────
def test_document_models():
    from app.models.document import DocumentCreate, DocumentInDB, DocumentResponse

    dc = DocumentCreate(filename="test.pdf", file_type="pdf", user_id="u1")
    assert dc.filename == "test.pdf"
    assert dc.file_type == "pdf"

    d = DocumentInDB(
        filename="f.pdf", file_type="pdf", user_id="u1",
        upload_path="/tmp/f.pdf", status="processing",
    )
    assert d.status == "processing"
    assert d.id is None
    assert d.chunk_count == 0

    dr = DocumentResponse(
        filename="f.pdf", file_type="pdf", user_id="u1",
        status="ready", created_at=datetime.utcnow(), chunk_count=3,
    )
    assert dr.status == "ready"
    assert dr.chunk_count == 3


def test_document_indb_with_id():
    from app.models.document import DocumentInDB
    from bson import ObjectId
    oid = ObjectId()
    d = DocumentInDB(
        **{"_id": oid, "filename": "x.pdf", "file_type": "pdf",
           "user_id": "u1", "upload_path": "/tmp/x.pdf", "status": "ready"}
    )
    assert d.id is not None


# ─── Utils helpers ───────────────────────────────────────────────────────────
def test_md5_hash():
    from app.utils.helpers import md5_hash
    result = md5_hash("hello")
    assert len(result) == 32
    assert result == md5_hash("hello")


def test_format_timestamp():
    from app.utils.helpers import format_timestamp
    assert format_timestamp(0.0) == "0:00"
    assert format_timestamp(65.5) == "1:05"
    assert format_timestamp(3661.0) == "61:01"


# ─── CacheService ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_cache_service_no_redis():
    from app.core.cache import CacheService
    svc = CacheService(None)
    assert await svc.get("k") is None
    await svc.set("k", "v", 60)
    await svc.delete("k")


@pytest.mark.asyncio
async def test_cache_service_with_redis(mock_redis):
    from app.core.cache import CacheService
    svc = CacheService(mock_redis)
    await svc.set("mykey", "myval", 60)
    assert await svc.get("mykey") == "myval"
    await svc.delete("mykey")
    assert await svc.get("mykey") is None


# ─── Database connect / close / generators ────────────────────────────────────
@pytest.mark.asyncio
async def test_get_database_and_redis():
    import app.core.database as db_module
    orig_c = db_module._motor_client
    orig_r = db_module._redis_client
    try:
        mock_client = MagicMock()
        mock_db = MagicMock()
        mock_client.__getitem__ = MagicMock(return_value=mock_db)
        db_module._motor_client = mock_client

        result = await db_module.get_database()
        assert result is mock_db

        mock_r = MagicMock()
        db_module._redis_client = mock_r
        result = await db_module.get_redis()
        assert result is mock_r
    finally:
        db_module._motor_client = orig_c
        db_module._redis_client = orig_r


@pytest.mark.asyncio
async def test_database_connect_close():
    import app.core.database as db_module
    orig_c = db_module._motor_client
    orig_r = db_module._redis_client
    try:
        with patch("app.core.database.AsyncIOMotorClient") as mock_motor_cls, \
             patch("app.core.database.from_url") as mock_from_url:

            mock_client = MagicMock()
            mock_motor_cls.return_value = mock_client
            mock_coll = AsyncMock()
            mock_coll.create_index = AsyncMock()
            mock_db_obj = MagicMock()
            mock_db_obj.__getitem__ = MagicMock(return_value=mock_coll)
            mock_client.__getitem__ = MagicMock(return_value=mock_db_obj)

            mock_redis = AsyncMock()
            mock_from_url.return_value = mock_redis
            mock_redis.ping = AsyncMock()

            await db_module.connect_to_mongo()
            assert db_module._motor_client is mock_client

            await db_module.close_mongo()
            mock_client.close.assert_called_once()

            await db_module.connect_to_redis()
            assert db_module._redis_client is mock_redis
            mock_redis.ping.assert_called_once()

            await db_module.close_redis()
            mock_redis.aclose.assert_called_once()
    finally:
        db_module._motor_client = orig_c
        db_module._redis_client = orig_r


@pytest.mark.asyncio
async def test_close_none_clients():
    import app.core.database as db_module
    orig_c = db_module._motor_client
    orig_r = db_module._redis_client
    try:
        db_module._motor_client = None
        db_module._redis_client = None
        await db_module.close_mongo()
        await db_module.close_redis()
    finally:
        db_module._motor_client = orig_c
        db_module._redis_client = orig_r


# ─── detect_file_type ─────────────────────────────────────────────────────────
def test_detect_file_type_by_extension():
    from app.api.upload import detect_file_type
    assert detect_file_type(b"", "doc.pdf") == "pdf"
    assert detect_file_type(b"", "song.mp3") == "audio"
    assert detect_file_type(b"", "clip.mp4") == "video"
    assert detect_file_type(b"", "track.wav") == "audio"
    assert detect_file_type(b"", "video.avi") == "video"


def test_detect_file_type_by_mime():
    from app.api.upload import detect_file_type
    mock_kind = MagicMock()

    mock_kind.mime = "audio/mpeg"
    with patch("app.api.upload.filetype.guess", return_value=mock_kind):
        assert detect_file_type(b"...", "file.xyz") == "audio"

    mock_kind.mime = "video/mp4"
    with patch("app.api.upload.filetype.guess", return_value=mock_kind):
        assert detect_file_type(b"...", "file.xyz") == "video"

    mock_kind.mime = "application/pdf"
    with patch("app.api.upload.filetype.guess", return_value=mock_kind):
        assert detect_file_type(b"...", "file.xyz") == "pdf"


def test_detect_file_type_unsupported():
    from app.api.upload import detect_file_type
    with patch("app.api.upload.filetype.guess", return_value=None):
        with pytest.raises(HTTPException) as exc:
            detect_file_type(b"...", "file.xyz")
        assert exc.value.status_code == 400


# ─── process_document background task ────────────────────────────────────────
@pytest.mark.asyncio
async def test_process_document_pdf_success(mock_db, mock_redis, tmp_path, monkeypatch):
    result = await mock_db["documents"].insert_one({
        "filename": "t.pdf", "file_type": "pdf", "user_id": "u1",
        "upload_path": str(tmp_path / "t.pdf"), "status": "processing",
        "chunk_count": 0, "created_at": datetime.utcnow(),
    })
    doc_id = str(result.inserted_id)
    (tmp_path / "t.pdf").write_bytes(b"fake pdf")

    async def fake_to_thread(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", fake_to_thread)

    with patch("app.services.pdf_service.extract_text_from_pdf", return_value="extracted text"), \
         patch("app.services.pdf_service.chunk_text", return_value=["chunk1", "chunk2"]), \
         patch("app.services.vector_store.VectorStoreService") as MockVS:

        mock_vs = MagicMock()
        mock_vs.add_document = AsyncMock()
        MockVS.return_value = mock_vs

        from app.api.upload import process_document
        await process_document(doc_id, str(tmp_path / "t.pdf"), "pdf", mock_db, mock_redis)

    doc = await mock_db["documents"].find_one({"_id": result.inserted_id})
    assert doc["status"] == "ready"
    assert doc["chunk_count"] == 2


@pytest.mark.asyncio
async def test_process_document_pdf_no_redis(mock_db, tmp_path, monkeypatch):
    result = await mock_db["documents"].insert_one({
        "filename": "t.pdf", "file_type": "pdf", "user_id": "u1",
        "upload_path": str(tmp_path / "t.pdf"), "status": "processing",
        "chunk_count": 0, "created_at": datetime.utcnow(),
    })
    doc_id = str(result.inserted_id)
    (tmp_path / "t.pdf").write_bytes(b"fake pdf")

    async def fake_to_thread(fn, *args, **kwargs):
        return fn(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", fake_to_thread)

    with patch("app.services.pdf_service.extract_text_from_pdf", return_value="text"), \
         patch("app.services.pdf_service.chunk_text", return_value=["c1"]), \
         patch("app.services.vector_store.VectorStoreService") as MockVS:

        mock_vs = MagicMock()
        mock_vs.add_document = AsyncMock()
        MockVS.return_value = mock_vs

        from app.api.upload import process_document
        await process_document(doc_id, str(tmp_path / "t.pdf"), "pdf", mock_db, None)

    doc = await mock_db["documents"].find_one({"_id": result.inserted_id})
    assert doc["status"] == "ready"


@pytest.mark.asyncio
async def test_process_document_audio_success(mock_db, tmp_path):
    result = await mock_db["documents"].insert_one({
        "filename": "t.mp3", "file_type": "audio", "user_id": "u1",
        "upload_path": str(tmp_path / "t.mp3"), "status": "processing",
        "chunk_count": 0, "created_at": datetime.utcnow(),
    })
    doc_id = str(result.inserted_id)
    (tmp_path / "t.mp3").write_bytes(b"fake audio")

    from app.models.transcript import Transcript, TranscriptSegment
    fake_transcript = Transcript(
        document_id=doc_id,
        segments=[
            TranscriptSegment(start=0.0, end=5.0, text="Hello world"),
            TranscriptSegment(start=5.0, end=10.0, text="Goodbye world"),
        ],
        full_text="Hello world Goodbye world",
    )

    with patch("app.services.transcription.WhisperTranscriptionService") as MockSvc, \
         patch("app.services.vector_store.VectorStoreService") as MockVS:

        mock_svc = MagicMock()
        mock_svc.transcribe_audio = AsyncMock(return_value=fake_transcript)
        MockSvc.return_value = mock_svc

        mock_vs = MagicMock()
        mock_vs.add_document = AsyncMock()
        MockVS.return_value = mock_vs

        from app.api.upload import process_document
        await process_document(doc_id, str(tmp_path / "t.mp3"), "audio", mock_db, None)

    doc = await mock_db["documents"].find_one({"_id": result.inserted_id})
    assert doc["status"] == "ready"
    assert doc["chunk_count"] == 2


@pytest.mark.asyncio
async def test_process_document_error_path(mock_db, tmp_path):
    result = await mock_db["documents"].insert_one({
        "filename": "t.pdf", "file_type": "pdf", "user_id": "u1",
        "upload_path": "/nonexistent/file.pdf", "status": "processing",
        "chunk_count": 0, "created_at": datetime.utcnow(),
    })
    doc_id = str(result.inserted_id)

    from app.api.upload import process_document
    await process_document(doc_id, "/nonexistent/file.pdf", "pdf", mock_db, None)

    doc = await mock_db["documents"].find_one({"_id": result.inserted_id})
    assert doc["status"] == "error"


# ─── Upload: get_document, delete/status error branches ───────────────────────
@pytest.mark.asyncio
async def test_get_document_by_id(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    resp = await auth_client.get(f"/api/v1/documents/{doc_id}")
    assert resp.status_code == 200
    assert resp.json()["file_type"] == "pdf"


@pytest.mark.asyncio
async def test_get_document_invalid_id(auth_client):
    resp = await auth_client.get("/api/v1/documents/invalid-id")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_document_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/documents/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_document_invalid_id(auth_client):
    resp = await auth_client.delete("/api/v1/documents/invalid-id")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_delete_document_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.delete(f"/api/v1/documents/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_status_invalid_id(auth_client):
    resp = await auth_client.get("/api/v1/documents/bad-id/status")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_status_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/documents/{ObjectId()}/status")
    assert resp.status_code == 404


# ─── Security: missing branches ───────────────────────────────────────────────
@pytest.mark.asyncio
async def test_token_missing_sub(async_client):
    from app.core.security import create_access_token
    token = create_access_token({"not_sub": "nobody"})
    resp = await async_client.get("/api/v1/auth/me",
                                  headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_token_user_not_in_db(async_client):
    from app.core.security import create_access_token
    token = create_access_token({"sub": "ghost@nowhere.com"})
    resp = await async_client.get("/api/v1/auth/me",
                                  headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


# ─── Google auth routes ───────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_google_auth_initiate(async_client):
    resp = await async_client.get("/api/v1/auth/google")
    assert resp.status_code in [200, 302, 501]


@pytest.mark.asyncio
async def test_google_auth_callback(async_client):
    resp = await async_client.get("/api/v1/auth/google/callback")
    assert resp.status_code in [200, 302, 501]


# ─── Chat: session routes and stream error branches ───────────────────────────
@pytest.mark.asyncio
async def test_get_session_invalid_id(auth_client):
    resp = await auth_client.get("/api/v1/chat/sessions/invalid")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_session_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/chat/sessions/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_session_success(auth_client, mock_db):
    user_id = str(auth_client._user["_id"])
    result = await mock_db["chat_sessions"].insert_one({
        "user_id": user_id,
        "document_id": "doc1",
        "messages": [{"role": "user", "content": "hi"}],
        "created_at": datetime.utcnow(),
    })
    session_id = str(result.inserted_id)
    resp = await auth_client.get(f"/api/v1/chat/sessions/{session_id}")
    assert resp.status_code == 200
    assert resp.json()["document_id"] == "doc1"


@pytest.mark.asyncio
async def test_delete_session_invalid_id(auth_client):
    resp = await auth_client.delete("/api/v1/chat/sessions/invalid")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_delete_session_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.delete(f"/api/v1/chat/sessions/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_session_success(auth_client, mock_db):
    user_id = str(auth_client._user["_id"])
    result = await mock_db["chat_sessions"].insert_one({
        "user_id": user_id,
        "document_id": "doc1",
        "messages": [],
        "created_at": datetime.utcnow(),
    })
    session_id = str(result.inserted_id)
    resp = await auth_client.delete(f"/api/v1/chat/sessions/{session_id}")
    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_chat_stream_invalid_doc_id(auth_client):
    resp = await auth_client.post("/api/v1/chat/stream", json={
        "document_id": "invalid-id",
        "message": "test",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_chat_stream_doc_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.post("/api/v1/chat/stream", json={
        "document_id": str(ObjectId()),
        "message": "test",
    })
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_chat_stream_doc_not_ready(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="processing")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)
    resp = await auth_client.post("/api/v1/chat/stream", json={
        "document_id": doc_id,
        "message": "test",
    })
    assert resp.status_code == 409


# ─── Summarize endpoint ────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_summarize_invalid_doc_id(auth_client):
    resp = await auth_client.get("/api/v1/summarize/bad-id")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_summarize_doc_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/summarize/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_summarize_doc_processing(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="processing")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)
    resp = await auth_client.get(f"/api/v1/summarize/{doc_id}")
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_summarize_success(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm = MagicMock()
        mock_resp = MagicMock()
        mock_resp.content = '["topic1", "topic2"]'
        mock_llm.ainvoke = AsyncMock(return_value=mock_resp)
        mock_llm_cls.return_value = mock_llm

        resp = await auth_client.get(f"/api/v1/summarize/{doc_id}")

    assert resp.status_code == 200
    data = resp.json()
    assert "summary" in data
    assert "key_topics" in data
    assert data["document_id"] == doc_id


# ─── Timestamps: missing branches ─────────────────────────────────────────────
@pytest.mark.asyncio
async def test_timestamps_invalid_doc_id(auth_client):
    resp = await auth_client.get("/api/v1/timestamps/bad-id")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_timestamps_doc_not_found(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/timestamps/{ObjectId()}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_timestamps_no_transcript(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)
    resp = await auth_client.get(f"/api/v1/timestamps/{doc_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_timestamp_search_no_transcript(auth_client):
    from bson import ObjectId
    resp = await auth_client.post(
        f"/api/v1/timestamps/{ObjectId()}/search",
        json={"query": "test"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_timestamps_from_mongo(auth_client, make_document, mock_db, make_transcript):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    transcript = make_transcript(document_id=doc_id)
    await mock_db["transcripts"].insert_one(transcript.model_dump())

    resp = await auth_client.get(f"/api/v1/timestamps/{doc_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["segments"]) == 2


@pytest.mark.asyncio
async def test_topics_no_transcript(auth_client):
    from bson import ObjectId
    resp = await auth_client.get(f"/api/v1/timestamps/{ObjectId()}/topics")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_topics_from_transcript(auth_client, make_document, mock_db, make_transcript):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    transcript = make_transcript(document_id=doc_id)
    await mock_db["transcripts"].insert_one(transcript.model_dump())

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm = MagicMock()
        mock_resp = MagicMock()
        mock_resp.content = '[{"name": "Topic 1", "keywords": ["kw1"]}]'
        mock_llm.ainvoke = AsyncMock(return_value=mock_resp)
        mock_llm_cls.return_value = mock_llm

        resp = await auth_client.get(f"/api/v1/timestamps/{doc_id}/topics")

    assert resp.status_code == 200
    assert "topics" in resp.json()


# ─── Main: lifespan ───────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_lifespan_startup_shutdown(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("app.main.connect_to_mongo", new=AsyncMock()) as _, \
         patch("app.main.connect_to_redis", new=AsyncMock()), \
         patch("app.main.close_mongo", new=AsyncMock()), \
         patch("app.main.close_redis", new=AsyncMock()), \
         patch("app.services.vector_store.VectorStoreService") as MockVS, \
         patch("app.services.llm_service.LLMService") as MockLLM:

        MockVS.return_value = MagicMock()
        MockLLM.return_value = MagicMock()

        import app.core.database as db_module
        orig_redis = db_module._redis_client
        db_module._redis_client = MagicMock()
        try:
            from app.main import lifespan, app as main_app
            async with lifespan(main_app):
                assert hasattr(main_app.state, "vector_store")
                assert hasattr(main_app.state, "llm_service")
        finally:
            db_module._redis_client = orig_redis


# ─── Health endpoint (lines 71-84) ────────────────────────────────────────────
@pytest.mark.asyncio
async def test_health_endpoint_with_errors(async_client):
    """Health endpoint logs errors but still returns 200."""
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "mongo" in data
    assert "redis" in data


# ─── Rate limiter dependency (lines 38-66) ────────────────────────────────────
@pytest.mark.asyncio
async def test_rate_limit_dep_no_redis():
    from app.core.rate_limiter import rate_limit
    dep = rate_limit(10, 60)
    request = MagicMock()
    await dep(request, current_user=None, redis=None)


@pytest.mark.asyncio
async def test_rate_limit_dep_with_redis(mock_redis):
    from app.core.rate_limiter import rate_limit
    dep = rate_limit(10, 60)
    request = MagicMock()
    request.url.path = "/test/path"
    request.client.host = "127.0.0.1"
    await dep(request, current_user=None, redis=mock_redis)


@pytest.mark.asyncio
async def test_rate_limit_dep_exceeded(mock_redis):
    from app.core.rate_limiter import rate_limit, RateLimiter

    limiter = RateLimiter(mock_redis, max_requests=1, window_seconds=60)
    await limiter.is_allowed("/over:127.0.0.1")

    dep = rate_limit(1, 60)
    request = MagicMock()
    request.url.path = "/over"
    request.client.host = "127.0.0.1"

    with pytest.raises(HTTPException) as exc:
        await dep(request, current_user=None, redis=mock_redis)
    assert exc.value.status_code == 429


# ─── get_vector_store dependency ──────────────────────────────────────────────
def test_get_vector_store_dep():
    from app.core.dependencies import get_vector_store
    mock_vs = MagicMock()
    request = MagicMock()
    request.app.state.vector_store = mock_vs
    assert get_vector_store(request) is mock_vs


# ─── VectorStore: _load_index path ────────────────────────────────────────────
@pytest.mark.asyncio
async def test_vector_store_load_from_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    import numpy as np

    def _mock_st():
        m = MagicMock()
        m.encode = MagicMock(
            side_effect=lambda texts, **kw: np.array(
                [[0.1] * 384] * (len(texts) if hasattr(texts, "__len__") else 1),
                dtype=np.float32,
            )
        )
        return m

    with patch("app.services.vector_store._get_embedding_model", side_effect=_mock_st):
        from app.services.vector_store import VectorStoreService

        vs1 = VectorStoreService()
        await vs1.add_document("docX", ["hello", "world"],
                               [{"chunk_index": 0}, {"chunk_index": 1}])

        vs2 = VectorStoreService()
        results = await vs2.similarity_search("docX", "hello", k=1)

    assert "docX" in vs2._indices
    assert len(results) >= 1


# ─── VectorStore: _get_embedding_model and edge-case branches ─────────────────
def test_vector_store_get_embedding_model():
    """Covers _get_embedding_model body (lines 17-18) using the sys.modules stub."""
    from app.services.vector_store import _get_embedding_model, _embed_texts
    import numpy as np
    model = _get_embedding_model()
    assert model is not None
    result = _embed_texts(["hello", "world"])
    assert isinstance(result, np.ndarray)
    assert result.shape[0] == 2


@pytest.mark.asyncio
async def test_vector_store_add_empty_chunks(tmp_path, monkeypatch):
    """Covers early return in add_document when chunks is empty."""
    monkeypatch.chdir(tmp_path)
    from app.services.vector_store import VectorStoreService
    vs = VectorStoreService()
    await vs.add_document("doc_empty", [], [])
    assert "doc_empty" not in vs._indices


@pytest.mark.asyncio
async def test_vector_store_search_unknown_doc(tmp_path, monkeypatch):
    """Covers the return [] when doc not in index and not on disk."""
    monkeypatch.chdir(tmp_path)
    from app.services.vector_store import VectorStoreService
    vs = VectorStoreService()
    results = await vs.similarity_search("nonexistent_doc", "query", k=5)
    assert results == []


@pytest.mark.asyncio
async def test_vector_store_search_empty_index(tmp_path, monkeypatch):
    """Covers return [] when index has 0 vectors (k becomes 0)."""
    monkeypatch.chdir(tmp_path)
    import faiss
    from app.services.vector_store import VectorStoreService, DIMENSION
    vs = VectorStoreService()
    vs._indices["doc_zero"] = faiss.IndexFlatIP(DIMENSION)
    vs._metadata["doc_zero"] = {}
    results = await vs.similarity_search("doc_zero", "query", k=5)
    assert results == []


# ─── PDF: extract_page_metadata ───────────────────────────────────────────────
def test_extract_page_metadata(tmp_path):
    from app.services.pdf_service import extract_page_metadata

    fake_pdf = tmp_path / "test.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4 fake")

    with patch("app.services.pdf_service.fitz.open") as mock_open:
        mock_doc = MagicMock()
        mock_doc.page_count = 5
        mock_doc.metadata = {"title": "Test Doc", "author": "Author X"}
        mock_open.return_value = mock_doc

        result = extract_page_metadata(str(fake_pdf))

    assert result["pages"] == 5
    assert result["title"] == "Test Doc"
    assert result["author"] == "Author X"


# ─── Transcription: get_topic_timestamps ──────────────────────────────────────
@pytest.mark.asyncio
async def test_get_topic_timestamps_no_segments():
    from app.services.transcription import WhisperTranscriptionService
    from app.models.transcript import Transcript

    t = Transcript(document_id="d", segments=[], full_text="", language="en")
    with patch("groq.AsyncGroq"):
        svc = WhisperTranscriptionService()
        result = await svc.get_topic_timestamps(t, "test topic", k=3)
    assert result == []


@pytest.mark.asyncio
async def test_get_topic_timestamps_with_segments(make_transcript):
    from app.services.transcription import WhisperTranscriptionService
    import numpy as np

    transcript = make_transcript()

    import numpy as np

    def _mock_st():
        m = MagicMock()
        m.encode = MagicMock(
            side_effect=lambda texts, **kw: np.array(
                [[0.5] * 384] * (len(texts) if hasattr(texts, "__len__") else 1),
                dtype=np.float32,
            )
        )
        return m

    with patch("groq.AsyncGroq"):
        with patch("sentence_transformers.SentenceTransformer", side_effect=lambda *a, **kw: _mock_st()):
            svc = WhisperTranscriptionService()
            result = await svc.get_topic_timestamps(transcript, "hello world", k=2)

    assert len(result) == 2


# ─── LLM: source paths in ask_question ────────────────────────────────────────
@pytest.mark.asyncio
async def test_ask_question_extracts_sources(mock_redis):
    from app.services.llm_service import LLMService

    mock_vs = MagicMock()
    mock_vs.similarity_search = AsyncMock(return_value=[
        {
            "text": "some text", "chunk_index": 0, "score": 0.9,
            "page_number": 2, "start_time": 3.0, "end_time": 7.0,
        },
        {
            "text": "other text", "chunk_index": 1, "score": 0.8,
        },
    ])

    async def fake_stream(messages):
        chunk = MagicMock()
        chunk.content = "answer text"
        yield chunk

    with patch("langchain_groq.ChatGroq") as mock_cls:
        mock_llm = MagicMock()
        mock_llm.astream = fake_stream
        mock_cls.return_value = mock_llm

        svc = LLMService(mock_vs, mock_redis)
        events = []
        async for raw in svc.ask_question("doc1", "What is it?", None):
            events.append(json.loads(raw))

    done = [e for e in events if e["type"] == "done"]
    assert len(done) == 1
    assert len(done[0]["sources"]) >= 1


@pytest.mark.asyncio
async def test_summarize_no_chunks(mock_redis):
    from app.services.llm_service import LLMService

    mock_vs = MagicMock()
    mock_vs.similarity_search = AsyncMock(return_value=[])

    with patch("langchain_groq.ChatGroq"):
        svc = LLMService(mock_vs, mock_redis)
        result = await svc.summarize_document("empty_doc")

    assert "No content" in result
