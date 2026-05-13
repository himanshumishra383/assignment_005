import pytest
import numpy as np
from unittest.mock import patch, MagicMock


def _make_st_mock(n_texts=None):
    """Return a mock SentenceTransformer that produces 384-dim float32 arrays."""
    mock_model = MagicMock()
    mock_model.encode = MagicMock(
        side_effect=lambda texts, **kw: np.array(
            [[0.1] * 384] * (len(texts) if hasattr(texts, "__len__") else 1),
            dtype=np.float32,
        )
    )
    return mock_model


@pytest.mark.asyncio
async def test_add_document_creates_embeddings(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("app.services.vector_store._get_embedding_model", return_value=_make_st_mock()):
        from app.services.vector_store import VectorStoreService
        vs = VectorStoreService()
        await vs.add_document("doc1", ["hello world", "foo bar"], [
            {"chunk_index": 0}, {"chunk_index": 1}
        ])

    assert "doc1" in vs._indices
    assert vs._indices["doc1"].ntotal == 2


@pytest.mark.asyncio
async def test_similarity_search_returns_top_k(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("app.services.vector_store._get_embedding_model", return_value=_make_st_mock()):
        from app.services.vector_store import VectorStoreService
        vs = VectorStoreService()
        await vs.add_document("doc2", ["chunk one", "chunk two", "chunk three"], [
            {"chunk_index": i} for i in range(3)
        ])
        results = await vs.similarity_search("doc2", "query text", k=2)

    assert len(results) == 2
    assert "text" in results[0]
    assert "score" in results[0]


@pytest.mark.asyncio
async def test_delete_document_removes_vectors(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("app.services.vector_store._get_embedding_model", return_value=_make_st_mock()):
        from app.services.vector_store import VectorStoreService
        vs = VectorStoreService()
        await vs.add_document("doc3", ["some text"], [{"chunk_index": 0}])
        assert "doc3" in vs._indices

        await vs.delete_document("doc3")

    assert "doc3" not in vs._indices
    assert not (tmp_path / "faiss_indices" / "doc3.index").exists()
