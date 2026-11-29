
from typing import Literal

from pydantic import BaseModel, Field


FailureType = Literal[
    "retrieval_failure",
    "generation_failure",
    "answer_quality_issue",
    "no_detected_failure",
    "insufficient_evidence",
]


class DiagnosisRequest(BaseModel):
    recall_at_k: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    reciprocal_rank: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    semantic_similarity: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    faithfulness_score: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    contradicted_claims: int = Field(
        default=0,
        ge=0,
    )

    unverifiable_claims: int = Field(
        default=0,
        ge=0,
    )


class DiagnosisThresholds(BaseModel):
    recall_at_k: float
    semantic_similarity: float
    faithfulness: float


class DiagnosisResponse(BaseModel):
    failure_type: FailureType
    retrieval_status: Literal[
        "poor",
        "adequate",
        "unknown",
    ]
    answer_status: Literal[
        "poor",
        "adequate",
        "unknown",
    ]
    explanation: str
    signals: list[str]
    recommendations: list[str]
    thresholds: DiagnosisThresholds
