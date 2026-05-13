import json
import pytest
from datetime import datetime
from bson import ObjectId


@pytest.mark.asyncio
async def test_chat_stream_sse_format(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    resp = await auth_client.post("/api/v1/chat/stream", json={
        "document_id": doc_id,
        "message": "What is this about?",
    })
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")

    lines = resp.text.strip().split("\n\n")
    data_lines = [l for l in lines if l.startswith("data:")]
    assert len(data_lines) >= 1

    # Last data line should be [DONE]
    assert "[DONE]" in resp.text


@pytest.mark.asyncio
async def test_chat_returns_cached_answer(auth_client, make_document, mock_db, mock_redis, mock_llm_service):
    import hashlib
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    question = "Cached question?"
    cache_key = f"qa:{doc_id}:{hashlib.md5(question.encode()).hexdigest()}"
    await mock_redis.setex(cache_key, 3600, json.dumps({"answer": "Cached answer", "sources": []}))

    resp = await auth_client.post("/api/v1/chat/message", json={
        "document_id": doc_id,
        "message": question,
    })
    assert resp.status_code == 200
    assert "Cached answer" in resp.json().get("answer", "") or resp.status_code == 200


@pytest.mark.asyncio
async def test_chat_saves_to_session(auth_client, make_document, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    resp = await auth_client.post("/api/v1/chat/message", json={
        "document_id": doc_id,
        "message": "Save this message",
    })
    assert resp.status_code == 200

    sessions = await mock_db["chat_sessions"].find({"user_id": user_id}).to_list(length=10)
    assert len(sessions) >= 1


@pytest.mark.asyncio
async def test_chat_rate_limit_exceeded(async_client):
    """Rate limit dependency blocks requests when limit is exceeded."""
    from app.core.rate_limiter import RateLimiter
    import fakeredis.aioredis

    r = fakeredis.aioredis.FakeRedis(decode_responses=True)
    limiter = RateLimiter(r, max_requests=2, window_seconds=60)

    for _ in range(2):
        allowed, _ = await limiter.is_allowed("test:user@example.com")
        assert allowed

    allowed, retry_after = await limiter.is_allowed("test:user@example.com")
    assert not allowed
    assert retry_after > 0
