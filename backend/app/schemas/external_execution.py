
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.schemas.external_rag import ExternalRAGTrace


ExecutionStatus = Literal[
    "pending",
    "running",
    "completed",
    "partially_completed",
    "failed",
]


ExecutionResultStatus = Literal[
    "success",
    "failed",
]


class ExternalExecutionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: int = Field(gt=0)

    dataset_id: int = Field(gt=0)

    source_name: str = Field(
        min_length=1,
        max_length=150,
    )

    max_questions: int = Field(
        default=10,
        ge=1,
        le=100,
    )

    @field_validator("source_name")
    @classmethod
    def validate_source_name(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Source name cannot be blank"
            )

        return value


class ExternalExecutionResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int

    execution_id: int

    example_id: int

    question: str

    status: ExecutionResultStatus

    http_status_code: int | None = None

    request_duration_seconds: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    normalized_trace: ExternalRAGTrace | None = None

    error_code: str | None = None

    error_message: str | None = None

    created_at: datetime


class ExternalExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int

    project_id: int

    connection_id: int

    dataset_id: int

    external_run_id: int | None = None

    status: ExecutionStatus

    total_count: int

    completed_count: int

    successful_count: int

    failed_count: int

    configuration_snapshot: dict

    error_message: str | None = None

    created_at: datetime

    started_at: datetime | None = None

    completed_at: datetime | None = None


class ExternalExecutionDetailResponse(
    ExternalExecutionResponse
):
    results: list[ExternalExecutionResultResponse] = Field(
        default_factory=list,
    )
