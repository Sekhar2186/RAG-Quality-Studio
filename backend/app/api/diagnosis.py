
from fastapi import APIRouter

from app.schemas.diagnosis import (
    DiagnosisRequest,
    DiagnosisResponse,
)

from app.services.diagnosis_service import (
    diagnose_rag_failure,
)


router = APIRouter(
    prefix="/api/diagnosis",
    tags=["RAG Failure Diagnosis"],
)


@router.post(
    "/analyze",
    response_model=DiagnosisResponse,
)
def analyze_failure(
    payload: DiagnosisRequest,
):
    return diagnose_rag_failure(
        recall_at_k=payload.recall_at_k,
        reciprocal_rank=payload.reciprocal_rank,
        semantic_similarity=payload.semantic_similarity,
        faithfulness_score=payload.faithfulness_score,
        contradicted_claims=payload.contradicted_claims,
        unverifiable_claims=payload.unverifiable_claims,
    )
