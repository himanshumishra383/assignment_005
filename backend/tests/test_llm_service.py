import json
import numpy as np
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


def _make_st_mock():
    mock_model = MagicMock()
    mock_model.encode = MagicMock(
        side_effect=lambda texts, **kw: np.array(
            [[0.1] * 384] * (len(texts) if hasattr(texts, "__len__") else 1),
            dtype=np.float32,
        )
    )
    return mock_model


@pytest.mark.asyncio
async def test_ask_question_streams_tokens(mock_vector_store, mock_redis):
    from app.services.llm_service import LLMService

    async def fake_astream(messages):
        for word in ["The", " answer", " is", " 42"]:
            chunk = MagicMock()
            chunk.content = word
            yield chunk

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm = MagicMock()
        mock_llm.astream = fake_astream
        mock_llm_cls.return_value = mock_llm

        svc = LLMService(mock_vector_store, mock_redis)
        events = []
        async for raw in svc.ask_question("doc1", "What is the answer?", None):
            events.append(json.loads(raw))

    tokens = [e for e in events if e["type"] == "token"]
    done_events = [e for e in events if e["type"] == "done"]
    assert len(tokens) >= 1
    assert len(done_events) == 1
    full = "".join(t["content"] for t in tokens)
    assert "42" in full


@pytest.mark.asyncio
async def test_summarize_document_uses_cache(mock_vector_store, mock_redis):
    from app.services.llm_service import LLMService
    await mock_redis.setex("summary:doc_cached", 86400, "Cached summary text")

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm_cls.return_value = MagicMock()
        svc = LLMService(mock_vector_store, mock_redis)
        result = await svc.summarize_document("doc_cached")

    assert result == "Cached summary text"
    mock_vector_store.similarity_search.assert_not_called()


@pytest.mark.asyncio
async def test_summarize_document_populates_cache(mock_vector_store, mock_redis):
    from app.services.llm_service import LLMService

    mock_chain_result = {"output_text": "Fresh summary"}

    with patch("langchain_groq.ChatGroq"):
        with patch("langchain.chains.summarize.load_summarize_chain") as mock_chain_fn:
            mock_chain = AsyncMock()
            mock_chain.ainvoke = AsyncMock(return_value=mock_chain_result)
            mock_chain_fn.return_value = mock_chain

            svc = LLMService(mock_vector_store, mock_redis)
            result = await svc.summarize_document("doc_fresh")

    assert result == "Fresh summary"
    cached = await mock_redis.get("summary:doc_fresh")
    assert cached == "Fresh summary"


@pytest.mark.asyncio
async def test_find_timestamps_for_answer(mock_vector_store, make_transcript):
    from app.services.llm_service import LLMService

    transcript = make_transcript()

    with patch("langchain_groq.ChatGroq"):
        with patch("sentence_transformers.SentenceTransformer", return_value=_make_st_mock()):
            svc = LLMService(mock_vector_store, None)
            results = await svc.find_timestamps_for_answer("test answer", transcript, k=2)

    assert len(results) == 2
    assert "start" in results[0]
    assert "confidence" in results[0]


@pytest.mark.asyncio
async def test_question_cached_on_second_call(mock_vector_store, mock_redis):
    from app.services.llm_service import LLMService

    async def fake_astream(messages):
        chunk = MagicMock()
        chunk.content = "cached answer"
        yield chunk

    with patch("langchain_groq.ChatGroq") as mock_llm_cls:
        mock_llm = MagicMock()
        mock_llm.astream = fake_astream
        mock_llm_cls.return_value = mock_llm

        svc = LLMService(mock_vector_store, mock_redis)
        # First call
        async for _ in svc.ask_question("doc1", "test q?", None):
            pass

        # Second call — should hit cache
        mock_llm.astream = AsyncMock(side_effect=Exception("Should not be called"))
        results = []
        async for raw in svc.ask_question("doc1", "test q?", None):
            results.append(json.loads(raw))

    token_events = [e for e in results if e["type"] == "token"]
    assert len(token_events) >= 1
