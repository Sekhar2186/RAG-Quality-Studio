
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    project_id: int = Field(gt=0)

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    top_k: int = Field(
        default=3,
        ge=1,
        le=20,
    )


class RetrievedChunk(BaseModel):
    vector_id: str
    chunk_id: int
    document_id: int
    chunk_index: int
    text: str
    similarity: float


class SearchResponse(BaseModel):
    project_id: int
    question: str
    top_k: int
    retrieved_count: int
    results: list[RetrievedChunk]


class IndexResponse(BaseModel):
    project_id: int
    documents_found: int
    chunks_indexed: int
    message: str
