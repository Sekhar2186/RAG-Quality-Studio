from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ExternalComparisonRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    baseline_run_id: int = Field(
        gt=0,
        strict=True,
    )

    optimized_run_id: int = Field(
        gt=0,
        strict=True,
    )

    k: int = Field(
        default=3,
        ge=1,
        le=100,
        strict=True,
    )

    include_semantic: bool = True

    include_faithfulness: bool = True

    @model_validator(mode="after")
    def validate_run_ids(self):

        if self.baseline_run_id == self.optimized_run_id:

            raise ValueError(
                "Baseline and optimized runs must be different"
            )

        return self