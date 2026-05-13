import io
import pytest


def _pdf_bytes():
    """Minimal valid PDF bytes."""
    return b"%PDF-1.4 1 0 obj<</Type/Catalog>>endobj\nxref\n0 1\n0000000000 65535 f\ntrailer<</Size 1>>\nstartxref\n9\n%%EOF"


def _audio_bytes():
    """MP3 header magic bytes."""
    return b"\xff\xfb\x90\x00" + b"\x00" * 100


def _video_bytes():
    """Minimal MP4-like bytes (ftyp box)."""
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isomiso2" + b"\x00" * 100


@pytest.mark.asyncio
async def test_upload_pdf_success(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.api.upload.process_document", lambda *a, **kw: None)

    import app.api.upload as upload_mod
    monkeypatch.setattr(upload_mod, "detect_file_type", lambda data, name: "pdf")

    from pathlib import Path
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))

    resp = await auth_client.post(
        "/api/v1/upload",
        files={"file": ("test.pdf", _pdf_bytes(), "application/pdf")},
    )
    assert resp.status_code == 202
    data = resp.json()
    assert data["file_type"] == "pdf"
    assert data["status"] == "processing"


@pytest.mark.asyncio
async def test_upload_audio_success(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.api.upload.process_document", lambda *a, **kw: None)
    import app.api.upload as upload_mod
    monkeypatch.setattr(upload_mod, "detect_file_type", lambda data, name: "audio")
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))

    resp = await auth_client.post(
        "/api/v1/upload",
        files={"file": ("test.mp3", _audio_bytes(), "audio/mpeg")},
    )
    assert resp.status_code == 202
    assert resp.json()["file_type"] == "audio"


@pytest.mark.asyncio
async def test_upload_video_success(auth_client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.api.upload.process_document", lambda *a, **kw: None)
    import app.api.upload as upload_mod
    monkeypatch.setattr(upload_mod, "detect_file_type", lambda data, name: "video")
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))

    resp = await auth_client.post(
        "/api/v1/upload",
        files={"file": ("test.mp4", _video_bytes(), "video/mp4")},
    )
    assert resp.status_code == 202
    assert resp.json()["file_type"] == "video"


@pytest.mark.asyncio
async def test_upload_invalid_type(auth_client, tmp_path, monkeypatch):
    from fastapi import HTTPException
    import app.api.upload as upload_mod

    def raise_http(data, name):
        raise HTTPException(status_code=400, detail="Unsupported file type")

    monkeypatch.setattr(upload_mod, "detect_file_type", raise_http)
    monkeypatch.setattr("app.core.config.settings.UPLOAD_DIR", str(tmp_path))

    resp = await auth_client.post(
        "/api/v1/upload",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_upload_too_large(auth_client, monkeypatch):
    monkeypatch.setattr("app.api.upload.MAX_BYTES", 10)

    resp = await auth_client.post(
        "/api/v1/upload",
        files={"file": ("big.pdf", b"X" * 100, "application/pdf")},
    )
    assert resp.status_code == 413


@pytest.mark.asyncio
async def test_get_documents_list(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id)
    await mock_db["documents"].insert_one(doc)

    resp = await auth_client.get("/api/v1/documents")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) >= 1
    assert docs[0]["filename"] == "test.pdf"


@pytest.mark.asyncio
async def test_delete_document(auth_client, make_document, mock_db):
    from bson import ObjectId
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id)
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    resp = await auth_client.delete(f"/api/v1/documents/{doc_id}")
    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_document_status_polling(auth_client, make_document, mock_db, mock_redis):
    from bson import ObjectId
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="processing")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    await mock_redis.setex(f"doc:{doc_id}:progress", 60, "50")

    resp = await auth_client.get(f"/api/v1/documents/{doc_id}/status")
    assert resp.status_code == 200
    assert resp.json()["status"] == "processing"
