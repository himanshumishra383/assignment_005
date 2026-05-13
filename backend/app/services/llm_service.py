import hashlib
import json
import logging
from typing import AsyncGenerator, List, Optional

from app.core.config import settings
from app.models.transcript import Transcript, TranscriptSegment
from app.services.vector_store import VectorStoreService

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are an expert assistant. Answer questions based ONLY on the provided context. "
    "If the context doesn't contain the answer, say so clearly. "
    "Always cite the source (page number or timestamp) when available."
)


class LLMService:
    def __init__(self, vector_store: VectorStoreService, redis=None):
        self.vector_store = vector_store
        self.redis = redis
        self._init_llm()

    def _init_llm(self):
        from langchain_groq import ChatGroq
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0,
            api_key=settings.GROQ_API_KEY,
        )

    async def ask_question(
        self,
        doc_id: str,
        question: str,
        session_id: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        cache_key = f"qa:{doc_id}:{hashlib.md5(question.encode()).hexdigest()}"

        # Cache hit — stream cached answer
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                yield json.dumps({"type": "token", "content": data["answer"]})
                yield json.dumps({"type": "done", "sources": data.get("sources", [])})
                return

        # Retrieve context
        chunks = await self.vector_store.similarity_search(doc_id, question, k=5)
        context_parts = []
        sources = []
        for chunk in chunks:
            context_parts.append(chunk.get("text", ""))
            source = {}
            if chunk.get("page_number") is not None:
                source["page"] = chunk["page_number"]
            if chunk.get("start_time") is not None:
                source["start"] = chunk["start_time"]
                source["end"] = chunk["end_time"]
                source["text"] = chunk.get("text", "")
            if source:
                sources.append(source)

        context = "\n\n".join(context_parts)
        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {question}"

        from langchain_core.messages import HumanMessage
        full_answer = ""
        async for chunk in self.llm.astream([HumanMessage(content=prompt)]):
            token = chunk.content
            if token:
                full_answer += token
                yield json.dumps({"type": "token", "content": token})

        # Cache result
        if self.redis:
            await self.redis.setex(
                cache_key,
                3600,
                json.dumps({"answer": full_answer, "sources": sources}),
            )

        yield json.dumps({"type": "done", "sources": sources})

    async def summarize_document(self, doc_id: str) -> str:
        cache_key = f"summary:{doc_id}"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                return cached

        chunks = await self.vector_store.similarity_search(doc_id, "summary overview main points", k=20)
        if not chunks:
            return "No content available to summarize."

        from langchain.chains.summarize import load_summarize_chain
        from langchain_core.documents import Document as LCDocument

        docs = [LCDocument(page_content=c.get("text", "")) for c in chunks]
        chain = load_summarize_chain(self.llm, chain_type="map_reduce")
        result = await chain.ainvoke({"input_documents": docs})
        summary = result.get("output_text", "")

        if self.redis and summary:
            await self.redis.setex(cache_key, 86400, summary)

        return summary

    async def find_timestamps_for_answer(
        self, answer: str, transcript: Transcript, k: int = 3
    ) -> List[dict]:
        if not transcript.segments:
            return []

        import asyncio
        import numpy as np
        from sentence_transformers import SentenceTransformer

        def _embed(texts):
            model = SentenceTransformer("all-MiniLM-L6-v2")
            return np.array(model.encode(texts, convert_to_numpy=True), dtype=np.float32)

        answer_emb = (await asyncio.to_thread(_embed, [answer]))[0]
        seg_texts = [s.text for s in transcript.segments]
        seg_embs = await asyncio.to_thread(_embed, seg_texts)

        answer_norm = answer_emb / (np.linalg.norm(answer_emb) + 1e-9)
        seg_norms = seg_embs / (np.linalg.norm(seg_embs, axis=1, keepdims=True) + 1e-9)
        scores = seg_norms @ answer_norm

        top_k = min(k, len(transcript.segments))
        top_indices = np.argsort(scores)[::-1][:top_k]

        return [
            {
                "start": transcript.segments[i].start,
                "end": transcript.segments[i].end,
                "text": transcript.segments[i].text,
                "confidence": float(scores[i]),
            }
            for i in top_indices
        ]
