
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EvaluationRequest(BaseModel):
    dataset_id: int
    k: int = Field(default=3, ge=1, le=100)


class MetricSummary(BaseModel):
    precision_at_k: float | None
    recall_at_k: float | None
    reciprocal_rank: float | None
    exact_match: float | None
    citation_validity: float | None


class EvaluationResultResponse(BaseModel):
    id: int
    run_id: int
    example_id: int

    precision_at_k: float | None
    recall_at_k: float | None
    reciprocal_rank: float | None
    exact_match: float
    citation_validity: float | None

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunResponse(BaseModel):
    id: int
    dataset_id: int
    k: int
    example_count: int
    summary: MetricSummary
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunDetailResponse(EvaluationRunResponse):
    results: list[EvaluationResultResponse]
