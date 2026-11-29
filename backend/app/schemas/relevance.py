
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RelevanceLabelRequest(BaseModel):
    relevant_chunk_ids: list[str] = Field(
        default_factory=list,
    )

    reviewed_chunk_ids: list[str] = Field(
        min_length=1,
    )


class RelevanceLabelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    example_id: int
    project_id: int
    relevant_chunk_ids: list[str]
    reviewed_chunk_ids: list[str]
    updated_at: datetime


class LabelingChunk(BaseModel):
    vector_id: str
    chunk_id: int
    document_id: int
    chunk_index: int
    text: str


class LabelingExample(BaseModel):
    example_id: int
    question: str
    reference_answer: str
    chunks: list[LabelingChunk]
    relevant_chunk_ids: list[str]
    labels_current: bool
    labels_saved: bool


class LabelingDatasetResponse(BaseModel):
    dataset_id: int
    project_id: int
    examples: list[LabelingExample]
