
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.external_execution import (
    ExternalExecutionCreate,
    ExecutionStatus,
)


AssessmentStatus = Literal[
    "completed",
    "blocked",
    "failed",
]

PersistenceStatus = Literal[
    "completed",
    "blocked",
    "failed",
    "skipped",
]

EvaluationStageStatus = Literal[
    "completed",
    "failed",
    "skipped",
]


class ExternalAssessmentOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    k: int = Field(
        default=3,
        ge=1,
        le=100,
    )

    include_semantic: bool = False

    include_faithfulness: bool = False

    include_diagnosis: bool = True

    include_advice: bool = True


class ExternalAssessmentCreate(
    ExternalExecutionCreate
):
    evaluation: ExternalAssessmentOptions = Field(
        default_factory=ExternalAssessmentOptions,
    )


class ExternalAssessmentResponse(BaseModel):

    assessment_status: AssessmentStatus

    execution_id: int

    project_id: int

    connection_id: int

    dataset_id: int

    external_run_id: int | None = None

    report_id: int | None = None

    execution_status: ExecutionStatus

    persistence_status: PersistenceStatus

    evaluation_status: EvaluationStageStatus

    total_count: int

    completed_count: int

    successful_count: int

    failed_count: int

    execution_coverage: float = Field(
        ge=0,
        le=1,
    )

    evaluation_options: ExternalAssessmentOptions

    evaluation: dict | None = None

    warnings: list[str] = Field(
        default_factory=list,
    )

    error_code: str | None = None

    error_message: str | None = None
