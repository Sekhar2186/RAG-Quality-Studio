
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentChunkResponse(BaseModel):
    id: int
    document_id: int
    chunk_index: int
    text: str
    start_char: int
    end_char: int

    model_config = ConfigDict(from_attributes=True)


class DocumentResponse(BaseModel):
    id: int
    project_id: int
    filename: str
    content_hash: str
    text_length: int
    chunk_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentDetailResponse(DocumentResponse):
    chunks: list[DocumentChunkResponse]
