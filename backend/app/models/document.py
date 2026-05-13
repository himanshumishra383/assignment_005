from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict
from app.models.user import PyObjectId

DocumentStatus = Literal["processing", "ready", "error"]
FileType = Literal["pdf", "audio", "video"]


class DocumentCreate(BaseModel):
    filename: str
    file_type: FileType
    user_id: str


class DocumentInDB(BaseModel):
    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    filename: str
    file_type: FileType
    user_id: str
    upload_path: str
    s3_url: Optional[str] = None
    transcript_id: Optional[str] = None
    chunk_count: int = 0
    status: DocumentStatus = "processing"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DocumentResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = Field(default=None, alias="_id")
    filename: str
    file_type: FileType
    user_id: str
    s3_url: Optional[str] = None
    chunk_count: int = 0
    status: DocumentStatus
    created_at: datetime
