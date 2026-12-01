
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RetrievedContext(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class EvaluationExampleCreate(BaseModel):
    question: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)
    generated_answer: str
    retrieved_contexts: list[RetrievedContext]

    relevant_context_ids: list[str] = Field(
        default_factory=list
    )

    citation_ids: list[str] = Field(
        default_factory=list
    )


class EvaluationExampleResponse(EvaluationExampleCreate):
    id: int
    dataset_id: int

    model_config = ConfigDict(
        from_attributes=True
    )


class DatasetCreate(BaseModel):
    project_id: int

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    description: str | None = None


class DatasetResponse(DatasetCreate):
    id: int
    created_at: datetime

    example_count: int = Field(ge=0)

    model_config = ConfigDict(
        from_attributes=True
    )


class DatasetDetailResponse(DatasetResponse):
    examples: list[EvaluationExampleResponse] = Field(
        default_factory=list
    )


class ImportResponse(BaseModel):
    dataset_id: int
    imported_count: int
    message: str
