
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.schemas.external_rag import ExternalRAGTrace


class RequestMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_field: str = Field(
        default="question",
        min_length=1,
        max_length=100,
    )

    @field_validator("question_field")
    @classmethod
    def validate_question_field(cls, value: str) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Question field cannot be blank"
            )

        return value


class ResponseMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_path: str = Field(
        default="answer",
        min_length=1,
        max_length=200,
    )

    contexts_path: str | None = Field(
        default="retrieved_contexts",
        max_length=200,
    )

    citations_path: str | None = Field(
        default="citation_ids",
        max_length=200,
    )

    generation_time_path: str | None = Field(
        default=None,
        max_length=200,
    )

    context_id_field: str = Field(
        default="id",
        min_length=1,
        max_length=100,
    )

    context_text_field: str = Field(
        default="text",
        min_length=1,
        max_length=100,
    )

    context_score_field: str | None = Field(
        default="score",
        max_length=100,
    )

    @field_validator(
        "answer_path",
        "contexts_path",
        "citations_path",
        "generation_time_path",
        "context_id_field",
        "context_text_field",
        "context_score_field",
    )
    @classmethod
    def validate_mapping_fields(
        cls,
        value: str | None,
    ) -> str | None:

        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError(
                "Mapping field cannot be blank"
            )

        return value


class ExternalConnectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: int = Field(gt=0)

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    endpoint_url: str = Field(
        min_length=1,
        max_length=2048,
    )

    http_method: Literal["POST"] = "POST"

    timeout_seconds: int = Field(
        default=30,
        ge=1,
        le=120,
    )

    request_mapping: RequestMapping = Field(
        default_factory=RequestMapping,
    )

    response_mapping: ResponseMapping = Field(
        default_factory=ResponseMapping,
    )

    @field_validator("name", "endpoint_url")
    @classmethod
    def validate_non_blank(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "Value cannot be blank"
            )

        return value


class ExternalConnectionResponse(
    ExternalConnectionCreate
):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )

    id: int

    created_at: datetime

    updated_at: datetime


class ConnectionTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        max_length=10000,
    )

    @field_validator("question")
    @classmethod
    def validate_question(
        cls,
        value: str,
    ) -> str:

        if not value.strip():
            raise ValueError(
                "Question cannot be blank"
            )

        return value


class ExternalConnectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    endpoint_url: str | None = Field(
        default=None,
        min_length=1,
        max_length=2048,
    )

    timeout_seconds: int | None = Field(
        default=None,
        ge=1,
        le=120,
    )

    request_mapping: RequestMapping | None = None

    response_mapping: ResponseMapping | None = None


class ConnectionTestResponse(BaseModel):

    success: bool

    connection_id: int

    http_status_code: int | None = None

    request_duration_seconds: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    trace: ExternalRAGTrace | None = None

    error_code: str | None = None

    error_message: str | None = None
