
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ExternalRetrievedContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    score: float | None = Field(default=None, allow_inf_nan=False)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id", "text")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value must not be blank")
        return value


class ExternalRAGTrace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    generated_answer: str
    reference_answer: str | None = None

    retrieved_contexts: list[ExternalRetrievedContext] | None = None
    citation_ids: list[str] | None = None
    relevant_context_ids: list[str] | None = None

    generation_time_seconds: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank")
        return value

    @model_validator(mode="after")
    def validate_context_ids(self):
        if self.retrieved_contexts is not None:
            ids = [context.id for context in self.retrieved_contexts]

            if len(ids) != len(set(ids)):
                raise ValueError("Retrieved context IDs must be unique")

        if self.citation_ids is not None:
            if any(not item.strip() for item in self.citation_ids):
                raise ValueError("Citation IDs must not be blank")

        if self.relevant_context_ids is not None:
            if any(not item.strip() for item in self.relevant_context_ids):
                raise ValueError("Relevant context IDs must not be blank")

        return self


class ExternalRAGTraceImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_name: str = Field(min_length=1, max_length=150)
    traces: list[ExternalRAGTrace] = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_name")
    @classmethod
    def validate_source_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Source name must not be blank")
        return value
