from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


MetricName = Literal[
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "exact_match",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
    "generation_time_seconds",
]


class MetricRequirement(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )

    metric: MetricName

    threshold: float = Field(ge=0)

    minimum_coverage: float = Field(
        default=0.90,
        gt=0,
        le=1,
    )

    mandatory: bool = True

    @model_validator(mode="after")
    def validate_threshold(self):

        if (
            self.metric != "generation_time_seconds"
            and self.threshold > 1
        ):
            raise ValueError(
                "Quality thresholds must be between 0 and 1."
            )

        return self


def default_metric_requirements():

    return [
        MetricRequirement(
            metric="recall_at_k",
            threshold=0.90,
        ),
        MetricRequirement(
            metric="citation_validity",
            threshold=1.0,
        ),
        MetricRequirement(
            metric="semantic_similarity",
            threshold=0.80,
        ),
        MetricRequirement(
            metric="faithfulness_score",
            threshold=0.90,
        ),
    ]


class ReadinessPolicy(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )

    policy_name: str = Field(
        default="Standard RAG Quality Policy",
        min_length=1,
        max_length=120,
    )

    risk_profile: Literal[
        "general",
        "elevated",
        "high_stakes",
    ] = "general"

    minimum_trace_count: int = Field(
        default=50,
        ge=1,
        le=1000,
    )

    minimum_unique_questions: int = Field(
        default=50,
        ge=1,
        le=1000,
    )

    minimum_diagnosis_coverage: float = Field(
        default=0.90,
        gt=0,
        le=1,
    )

    minimum_critical_failure_coverage: float = Field(
        default=0.90,
        gt=0,
        le=1,
    )

    maximum_critical_failure_rate: float = Field(
        default=0.0,
        ge=0,
        le=1,
    )

    maximum_evaluator_review_rate: float = Field(
        default=0.0,
        ge=0,
        le=1,
    )

    maximum_execution_error_rate: float = Field(
        default=0.0,
        ge=0,
        le=1,
    )

    require_human_review: bool = True

    metric_requirements: list[MetricRequirement] = Field(
        default_factory=default_metric_requirements,
        min_length=1,
        max_length=8,
    )

    @model_validator(mode="after")
    def validate_policy(self):

        if not self.policy_name.strip():
            raise ValueError(
                "Policy name cannot be blank."
            )

        names = [
            requirement.metric
            for requirement in self.metric_requirements
        ]

        if len(names) != len(set(names)):
            raise ValueError(
                "Duplicate metric requirements are not allowed."
            )

        if not any(
            requirement.mandatory
            for requirement in self.metric_requirements
        ):
            raise ValueError(
                "At least one metric must be mandatory."
            )

        if self.risk_profile == "high_stakes":

            if not self.require_human_review:
                raise ValueError(
                    "High-stakes policies require human review."
                )

            if self.maximum_critical_failure_rate != 0:
                raise ValueError(
                    "High-stakes policies cannot permit "
                    "detected critical failures."
                )

        return self


class ReadinessRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    k: int = Field(
        default=3,
        ge=1,
        le=100,
    )

    include_semantic: bool = True

    include_faithfulness: bool = True

    policy: ReadinessPolicy = Field(
        default_factory=ReadinessPolicy,
    )