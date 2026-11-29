
from pydantic import BaseModel, Field


class FaithfulnessRequest(BaseModel):
    generated_answer: str = Field(
        min_length=1,
        max_length=5000,
    )

    retrieved_contexts: list[dict] = Field(
        min_length=1,
        max_length=10,
    )


class ClaimResult(BaseModel):
    claim: str
    verdict: str
    reason: str


class FaithfulnessResponse(BaseModel):
    faithfulness_score: float | None
    supported_claims: int
    contradicted_claims: int
    unverifiable_claims: int
    total_claims: int
    claims: list[ClaimResult]
