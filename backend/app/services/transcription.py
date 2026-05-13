import asyncio
import logging
import uuid
from pathlib import Path
from typing import List, Optional

from app.core.config import settings
from app.models.transcript import Transcript, TranscriptSegment

logger = logging.getLogger(__name__)


class WhisperTranscriptionService:
    def __init__(self):
        import groq
        self.client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY)

    async def transcribe_audio(self, file_path: str, doc_id: str, redis=None) -> Transcript:
        # Check cache
        if redis:
            cached = await redis.get(f"transcript:{doc_id}")
            if cached:
                return Transcript.model_validate_json(cached)

        import aiofiles
        async with aiofiles.open(file_path, "rb") as f:
            audio_data = await f.read()

        import io
        audio_file = io.BytesIO(audio_data)
        audio_file.name = Path(file_path).name

        response = await self.client.audio.transcriptions.create(
            model="whisper-large-v3",
            file=audio_file,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

        segments = []
        for seg in (response.segments or []):
            segments.append(TranscriptSegment(
                start=getattr(seg, "start", 0.0),
                end=getattr(seg, "end", 0.0),
                text=getattr(seg, "text", "").strip(),
            ))

        full_text = " ".join(s.text for s in segments) or (getattr(response, "text", "") or "")
        transcript = Transcript(
            document_id=doc_id,
            segments=segments,
            full_text=full_text,
            language=getattr(response, "language", "en") or "en",
        )

        if redis:
            await redis.setex(f"transcript:{doc_id}", 86400, transcript.model_dump_json())

        return transcript

    async def extract_audio_from_video(self, video_path: str) -> str:
        output_path = str(Path(settings.UPLOAD_DIR) / f"temp_{uuid.uuid4()}.wav")
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-i", video_path,
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            output_path, "-y",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {stderr.decode()}")
        return output_path

    async def get_topic_timestamps(
        self, transcript: Transcript, topic: str, k: int = 3
    ) -> List[TranscriptSegment]:
        if not transcript.segments:
            return []

        import numpy as np
        from sentence_transformers import SentenceTransformer

        def _embed(texts):
            model = SentenceTransformer("all-MiniLM-L6-v2")
            return np.array(model.encode(texts, convert_to_numpy=True), dtype=np.float32)

        topic_emb = (await asyncio.to_thread(_embed, [topic]))[0]
        seg_texts = [s.text for s in transcript.segments]
        seg_embs = await asyncio.to_thread(_embed, seg_texts)

        topic_norm = topic_emb / (np.linalg.norm(topic_emb) + 1e-9)
        seg_norms = seg_embs / (np.linalg.norm(seg_embs, axis=1, keepdims=True) + 1e-9)
        scores = seg_norms @ topic_norm

        top_k = min(k, len(transcript.segments))
        top_indices = np.argsort(scores)[::-1][:top_k]
        return [transcript.segments[i] for i in top_indices]
