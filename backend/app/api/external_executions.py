
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

from app.db.database import get_db

from app.models.external_execution import (
    ExternalExecution,
)

from app.schemas.external_execution import (
    ExternalExecutionCreate,
    ExternalExecutionResponse,
    ExternalExecutionDetailResponse,
    ExecutionStatus,
)

from app.services.external_execution_service import (
    ExecutionValidationError,
    load_execution,
    run_external_execution,
)

from app.services.external_trace_persistence_service import (
    TracePersistenceError,
    persist_execution_traces,
)

router = APIRouter(
    prefix="/api/external-executions",
    tags=["External Executions"],
)


@router.post(
    "/",
    response_model=ExternalExecutionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_external_execution(
    request: ExternalExecutionCreate,
    db: Session = Depends(get_db),
):

    try:

        return run_external_execution(
            db,
            request,
        )

    except ExecutionValidationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.get(
    "/",
    response_model=list[ExternalExecutionResponse],
)
def list_external_executions(
    project_id: int | None = Query(
        default=None,
        gt=0,
    ),
    connection_id: int | None = Query(
        default=None,
        gt=0,
    ),
    dataset_id: int | None = Query(
        default=None,
        gt=0,
    ),
    execution_status: ExecutionStatus | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
):

    statement = select(
        ExternalExecution
    )

    if project_id is not None:

        statement = statement.where(
            ExternalExecution.project_id
            == project_id
        )

    if connection_id is not None:

        statement = statement.where(
            ExternalExecution.connection_id
            == connection_id
        )

    if dataset_id is not None:

        statement = statement.where(
            ExternalExecution.dataset_id
            == dataset_id
        )

    if execution_status is not None:

        statement = statement.where(
            ExternalExecution.status
            == execution_status
        )

    statement = (
        statement
        .order_by(
            ExternalExecution.id.desc()
        )
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{execution_id}",
    response_model=ExternalExecutionDetailResponse,
)
def get_external_execution(
    execution_id: int,
    db: Session = Depends(get_db),
):

    try:

        return load_execution(
            db,
            execution_id,
        )

    except ExecutionValidationError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error


@router.post(
    "/{execution_id}/persist",
    response_model=ExternalExecutionDetailResponse,
)
def persist_external_execution(
    execution_id: int,
    db: Session = Depends(get_db),
):

    try:

        persist_execution_traces(
            db=db,
            execution_id=execution_id,
        )

        return load_execution(
            db,
            execution_id,
        )

    except TracePersistenceError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error

    except OperationalError as error:

        db.rollback()

        raise HTTPException(
            status_code=503,
            detail=(
                "Database temporarily unavailable. "
                "Retry trace persistence."
            ),
        ) from error
