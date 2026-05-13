import sys
import numpy as np
from unittest.mock import MagicMock

# Stub heavy ML deps before any test module imports them.
# sentence_transformers pulls in torch which crashes on this machine's Python/torch build.
_st_mock = MagicMock()
_st_mock.SentenceTransformer.return_value.encode.side_effect = (
    lambda texts, **kw: np.array([[0.1] * 384] * len(texts), dtype=np.float32)
)
sys.modules.setdefault("sentence_transformers", _st_mock)
sys.modules.setdefault("torch", MagicMock())
sys.modules.setdefault("tqdm", MagicMock())

import pytest
import pytest_asyncio
from datetime import datetime
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock


@pytest_asyncio.fixture
async def mock_db():
    from mongomock_motor import AsyncMongoMockClient
    client = AsyncMongoMockClient()
    db = client["test_db"]
    await db["users"].create_index("email", unique=True)
    yield db


@pytest_asyncio.fixture
async def mock_redis():
    import fakeredis.aioredis
    r = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield r
    await r.aclose()


@pytest_asyncio.fixture
async def mock_vector_store():
    vs = MagicMock()
    vs.add_document = AsyncMock(return_value=None)
    vs.similarity_search = AsyncMock(return_value=[
        {"text": "Sample context text", "chunk_index": 0, "score": 0.9}
    ])
    vs.delete_document = AsyncMock(return_value=None)
    return vs


@pytest_asyncio.fixture
async def mock_llm_service():
    svc = MagicMock()

    async def fake_ask(*args, **kwargs):
        import json
        yield json.dumps({"type": "token", "content": "Hello"})
        yield json.dumps({"type": "done", "sources": []})

    svc.ask_question = fake_ask
    svc.summarize_document = AsyncMock(return_value="This is a summary.")
    svc.find_timestamps_for_answer = AsyncMock(return_value=[
        {"start": 1.0, "end": 5.0, "text": "test", "confidence": 0.9}
    ])
    return svc


@pytest_asyncio.fixture
async def async_client(mock_db, mock_redis, mock_vector_store, mock_llm_service):
    from app.main import app
    from app.core.database import get_database, get_redis

    async def override_db():
        return mock_db

    async def override_redis():
        return mock_redis

    app.dependency_overrides[get_database] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.state.vector_store = mock_vector_store
    app.state.llm_service = mock_llm_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def make_user():
    def _make(**kwargs):
        return {
            "email": kwargs.get("email", "test@example.com"),
            "full_name": kwargs.get("full_name", "Test User"),
            "hashed_password": kwargs.get(
                "hashed_password",
                "$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW",
            ),
            "is_active": True,
            "created_at": datetime.utcnow(),
        }
    return _make


@pytest.fixture
def make_document():
    def _make(**kwargs):
        return {
            "filename": kwargs.get("filename", "test.pdf"),
            "file_type": kwargs.get("file_type", "pdf"),
            "user_id": kwargs.get("user_id", "user123"),
            "upload_path": kwargs.get("upload_path", "/tmp/test.pdf"),
            "status": kwargs.get("status", "ready"),
            "chunk_count": kwargs.get("chunk_count", 5),
            "created_at": datetime.utcnow(),
        }
    return _make


@pytest.fixture
def make_transcript():
    from app.models.transcript import Transcript, TranscriptSegment

    def _make(**kwargs):
        return Transcript(
            document_id=kwargs.get("document_id", "doc123"),
            segments=[
                TranscriptSegment(start=0.0, end=5.0, text="Hello world"),
                TranscriptSegment(start=5.0, end=10.0, text="This is a test"),
            ],
            full_text="Hello world This is a test",
            language="en",
        )
    return _make


@pytest_asyncio.fixture
async def auth_client(async_client, make_user, mock_db):
    """Client with an authenticated user via Bearer token."""
    user = make_user()
    result = await mock_db["users"].insert_one(user)
    user["_id"] = result.inserted_id

    from app.core.security import create_access_token
    token = create_access_token({"sub": user["email"]})
    async_client.headers["Authorization"] = f"Bearer {token}"
    async_client._user = user
    yield async_client
    async_client.headers.pop("Authorization", None)
