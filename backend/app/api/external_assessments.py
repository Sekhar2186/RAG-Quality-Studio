
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from sqlalchemy.orm import Session

from app.db.database import get_db

from app.schemas.external_assessment import (
    ExternalAssessmentCreate,
    ExternalAssessmentOptions,
    ExternalAssessmentResponse,
)

from app.services.external_execution_service import (
    ExecutionValidationError,
)

from app.services.external_assessment_service import (
    run_external_assessment,
    evaluate_existing_execution,
)


router = APIRouter(
    prefix="/api/external-assessments",
    tags=["External Assessments"],
)


@router.post(
    "/",
    response_model=ExternalAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_external_assessment(
    request: ExternalAssessmentCreate,
    db: Session = Depends(get_db),
):

    try:

        return run_external_assessment(
            db=db,
            request=request,
        )

    except ExecutionValidationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.post(
    "/{execution_id}/evaluate",
    response_model=ExternalAssessmentResponse,
)
def retry_external_assessment(
    execution_id: int,
    request: ExternalAssessmentOptions,
    db: Session = Depends(get_db),
):

    try:

        return evaluate_existing_execution(
            db=db,
            execution_id=execution_id,
            options=request,
            recover_persistence=True,
        )

    except ExecutionValidationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
