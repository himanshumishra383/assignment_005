from typing import Optional, List
from pydantic import BaseModel, Field, model_validator


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    speaker: Optional[str] = None


class Transcript(BaseModel):
    document_id: str
    segments: List[TranscriptSegment] = []
    full_text: str = ""
    language: str = "en"
    duration_seconds: float = 0.0

    @model_validator(mode="after")
    def compute_duration(self):
        if self.segments and self.duration_seconds == 0.0:
            self.duration_seconds = self.segments[-1].end
        return self
