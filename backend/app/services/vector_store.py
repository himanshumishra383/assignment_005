import asyncio
import logging
import pickle
from pathlib import Path
from typing import List, Optional

import faiss
import numpy as np

logger = logging.getLogger(__name__)

FAISS_DIR = Path("faiss_indices")
DIMENSION = 384  # all-MiniLM-L6-v2


def _get_embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")


def _embed_texts(texts: List[str]) -> np.ndarray:
    model = _get_embedding_model()
    return np.array(model.encode(texts, convert_to_numpy=True), dtype=np.float32)


class VectorStoreService:
    def __init__(self):
        self._indices: dict = {}  # doc_id -> faiss.Index
        self._metadata: dict = {}  # doc_id -> {int_id: metadata_dict}
        FAISS_DIR.mkdir(parents=True, exist_ok=True)

    def _load_index(self, doc_id: str) -> Optional[faiss.Index]:
        index_path = FAISS_DIR / f"{doc_id}.index"
        meta_path = FAISS_DIR / f"{doc_id}.meta"
        if index_path.exists() and meta_path.exists():
            index = faiss.read_index(str(index_path))
            with open(meta_path, "rb") as f:
                self._metadata[doc_id] = pickle.load(f)
            return index
        return None

    def _save_index(self, doc_id: str, index: faiss.Index):
        faiss.write_index(index, str(FAISS_DIR / f"{doc_id}.index"))
        with open(FAISS_DIR / f"{doc_id}.meta", "wb") as f:
            pickle.dump(self._metadata.get(doc_id, {}), f)

    async def add_document(self, doc_id: str, chunks: List[str], metadata: List[dict]):
        if not chunks:
            return

        embeddings = await asyncio.to_thread(_embed_texts, chunks)
        faiss.normalize_L2(embeddings)

        index = faiss.IndexFlatIP(DIMENSION)
        index.add(embeddings)

        self._indices[doc_id] = index
        self._metadata[doc_id] = {i: {**metadata[i], "text": chunks[i]} for i in range(len(chunks))}
        self._save_index(doc_id, index)
        logger.info(f"Added {len(chunks)} chunks for document {doc_id}")

    async def similarity_search(self, doc_id: str, query: str, k: int = 5) -> List[dict]:
        if doc_id not in self._indices:
            index = await asyncio.to_thread(self._load_index, doc_id)
            if index is None:
                return []
            self._indices[doc_id] = index

        index = self._indices[doc_id]
        query_embedding = await asyncio.to_thread(_embed_texts, [query])
        faiss.normalize_L2(query_embedding)

        k = min(k, index.ntotal)
        if k == 0:
            return []

        scores, ids = index.search(query_embedding, k)
        meta = self._metadata.get(doc_id, {})
        results = []
        for score, idx in zip(scores[0], ids[0]):
            if idx == -1:  # pragma: no cover
                continue
            entry = meta.get(int(idx), {}).copy()
            entry["score"] = float(score)
            results.append(entry)
        return results

    async def delete_document(self, doc_id: str):
        self._indices.pop(doc_id, None)
        self._metadata.pop(doc_id, None)
        for ext in [".index", ".meta"]:
            path = FAISS_DIR / f"{doc_id}{ext}"
            if path.exists():
                path.unlink()
        logger.info(f"Deleted vectors for document {doc_id}")
