
from fastapi import APIRouter, HTTPException

from app.schemas.faithfulness import (
    FaithfulnessRequest,
    FaithfulnessResponse,
)

from app.services.faithfulness_service import (
    FaithfulnessError,
    evaluate_faithfulness,
)


router = APIRouter(
    prefix="/api/faithfulness",
    tags=["Faithfulness Evaluation"],
)


@router.post(
    "/evaluate",
    response_model=FaithfulnessResponse,
)
def evaluate_answer(
    payload: FaithfulnessRequest,
):
    for context in payload.retrieved_contexts:
        if (
            not isinstance(context.get("text"), str)
            or not context["text"].strip()
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    "Every retrieved context must "
                    "contain nonempty text."
                ),
            )

    try:
        return evaluate_faithfulness(
            generated_answer=payload.generated_answer,
            retrieved_contexts=payload.retrieved_contexts,
        )

    except FaithfulnessError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )
