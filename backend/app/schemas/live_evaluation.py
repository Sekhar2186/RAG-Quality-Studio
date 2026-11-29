
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LiveEvaluationRequest(BaseModel):
    dataset_id: int = Field(gt=0)
    k: int = Field(default=3, ge=1, le=5)

    relevant_chunk_ids: dict[str, list[str]] = Field(
        default_factory=dict
    )


class LiveEvaluationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    example_id: int

    question: str
    reference_answer: str
    generated_answer: str

    retrieved_contexts: list[dict]
    citation_ids: list[str]
    relevant_context_ids: list[str]

    precision_at_k: float | None
    recall_at_k: float | None
    reciprocal_rank: float | None
    exact_match: float
    citation_validity: float | None

    generation_time_seconds: float

    semantic_similarity: float | None = None
    faithfulness_score: float | None = None

    supported_claims: int | None = None
    contradicted_claims: int | None = None
    unverifiable_claims: int | None = None

    faithfulness_claims: list[dict] | None = None
    diagnosis: dict | None = None


class LiveEvaluationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int
    project_id: int
    k: int
    model: str
    example_count: int
    summary: dict
    created_at: datetime


class LiveEvaluationRunDetailResponse(
    LiveEvaluationRunResponse
):
    results: list[LiveEvaluationResultResponse]
