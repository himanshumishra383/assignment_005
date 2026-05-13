import json
import pytest
from datetime import datetime


@pytest.mark.asyncio
async def test_get_all_timestamps(auth_client, make_document, make_transcript, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready", file_type="audio")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    transcript = make_transcript(document_id=doc_id)
    await mock_db["transcripts"].insert_one(transcript.model_dump())

    resp = await auth_client.get(f"/api/v1/timestamps/{doc_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "segments" in data
    assert len(data["segments"]) == 2
    assert data["segments"][0]["text"] == "Hello world"


@pytest.mark.asyncio
async def test_search_timestamps_by_query(auth_client, make_document, make_transcript, mock_db):
    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready", file_type="audio")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    transcript = make_transcript(document_id=doc_id)
    await mock_db["transcripts"].insert_one(transcript.model_dump())

    resp = await auth_client.post(f"/api/v1/timestamps/{doc_id}/search", json={"query": "hello"})
    assert resp.status_code == 200
    data = resp.json()
    assert "matches" in data
    assert len(data["matches"]) >= 1


@pytest.mark.asyncio
async def test_extract_topics(auth_client, make_document, make_transcript, mock_db):
    from unittest.mock import patch, MagicMock, AsyncMock

    user_id = str(auth_client._user["_id"])
    doc = make_document(user_id=user_id, status="ready", file_type="audio")
    result = await mock_db["documents"].insert_one(doc)
    doc_id = str(result.inserted_id)

    transcript = make_transcript(document_id=doc_id)
    await mock_db["transcripts"].insert_one(transcript.model_dump())

    mock_resp = MagicMock()
    mock_resp.content = '[{"name": "Greetings", "keywords": ["hello", "world"]}]'

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_resp)
        mock_llm_cls.return_value = mock_llm

        resp = await auth_client.get(f"/api/v1/timestamps/{doc_id}/topics")

    assert resp.status_code == 200
    data = resp.json()
    assert "topics" in data
