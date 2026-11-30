
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.project import Project
from app.models.external_connection import ExternalConnection
from app.models.external_execution import ExternalExecution

from app.schemas.external_connection import (
    ExternalConnectionCreate,
    ExternalConnectionResponse,
    ExternalConnectionUpdate,
    ConnectionTestRequest,
    ConnectionTestResponse,
)

from app.services.endpoint_security_service import (
    EndpointSecurityError,
    validate_endpoint_url,
)

from app.services.external_http_service import (
    execute_external_question,
)



router = APIRouter(
    prefix="/api/external-connections",
    tags=["External Connections"],
)


def get_connection_or_404(
    connection_id: int,
    db: Session,
) -> ExternalConnection:

    connection = db.get(
        ExternalConnection,
        connection_id,
    )

    if connection is None:
        raise HTTPException(
            status_code=404,
            detail="External connection not found",
        )

    return connection


def validate_connection_endpoint(
    endpoint_url: str,
) -> None:

    try:
        validate_endpoint_url(endpoint_url)

    except EndpointSecurityError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


def connection_configuration(
    connection: ExternalConnection,
) -> ExternalConnectionCreate:

    return ExternalConnectionCreate.model_validate(
        {
            "project_id": connection.project_id,
            "name": connection.name,
            "description": connection.description,
            "endpoint_url": connection.endpoint_url,
            "http_method": connection.http_method,
            "timeout_seconds": connection.timeout_seconds,
            "request_mapping": connection.request_mapping,
            "response_mapping": connection.response_mapping,
        }
    )


@router.post(
    "/",
    response_model=ExternalConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_external_connection(
    request: ExternalConnectionCreate,
    db: Session = Depends(get_db),
):

    project = db.get(Project, request.project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    validate_connection_endpoint(
        request.endpoint_url
    )

    connection = ExternalConnection(
        **request.model_dump(mode="json")
    )

    try:
        db.add(connection)
        db.commit()
        db.refresh(connection)

    except Exception:
        db.rollback()
        raise

    return connection


@router.get(
    "/",
    response_model=list[ExternalConnectionResponse],
)
def list_external_connections(
    project_id: int | None = Query(
        default=None,
        gt=0,
    ),
    db: Session = Depends(get_db),
):

    statement = select(ExternalConnection)

    if project_id is not None:
        statement = statement.where(
            ExternalConnection.project_id == project_id
        )

    statement = statement.order_by(
        ExternalConnection.id.desc()
    )

    return db.scalars(statement).all()


@router.get(
    "/{connection_id}",
    response_model=ExternalConnectionResponse,
)
def get_external_connection(
    connection_id: int,
    db: Session = Depends(get_db),
):

    return get_connection_or_404(
        connection_id,
        db,
    )


@router.patch(
    "/{connection_id}",
    response_model=ExternalConnectionResponse,
)
def update_external_connection(
    connection_id: int,
    request: ExternalConnectionUpdate,
    db: Session = Depends(get_db),
):

    connection = get_connection_or_404(
        connection_id,
        db,
    )

    current = connection_configuration(
        connection
    ).model_dump(mode="json")

    updates = request.model_dump(
        mode="json",
        exclude_unset=True,
    )

    if not updates:
        return connection

    current.update(updates)

    try:
        validated = (
            ExternalConnectionCreate.model_validate(
                current
            )
        )

    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail="Invalid connection configuration",
        ) from error

    validate_connection_endpoint(
        validated.endpoint_url
    )

    validated_data = validated.model_dump(
        mode="json"
    )

    for field in updates:
        setattr(
            connection,
            field,
            validated_data[field],
        )

    try:
        db.commit()
        db.refresh(connection)

    except Exception:
        db.rollback()
        raise

    return connection


@router.delete(
    "/{connection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_external_connection(
    connection_id: int,
    db: Session = Depends(get_db),
):

    connection = get_connection_or_404(
        connection_id,
        db,
    )

    existing_execution = db.scalar(
        select(ExternalExecution.id)
        .where(
            ExternalExecution.connection_id
            == connection_id
        )
        .limit(1)
    )

    if existing_execution is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Connection has execution history "
                "and cannot be deleted"
            ),
        )

    try:
        db.delete(connection)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return None


@router.post(
    "/{connection_id}/test",
    response_model=ConnectionTestResponse,
)
def test_external_connection(
    connection_id: int,
    request: ConnectionTestRequest,
    db: Session = Depends(get_db),
):

    connection = get_connection_or_404(
        connection_id,
        db,
    )

    configuration = connection_configuration(
        connection
    )

    db.rollback()

    result = execute_external_question(
        connection=configuration,
        question=request.question,
    )

    return ConnectionTestResponse(
        success=result.success,
        connection_id=connection_id,
        http_status_code=result.http_status_code,
        request_duration_seconds=(
            result.request_duration_seconds
        ),
        trace=result.trace,
        error_code=result.error_code,
        error_message=result.error_message,
    )
