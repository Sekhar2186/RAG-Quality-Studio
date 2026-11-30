
import logging

from copy import deepcopy
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.project import Project

from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)

from app.models.external_connection import (
    ExternalConnection,
)

from app.models.external_execution import (
    ExternalExecution,
    ExternalExecutionResult,
)

from app.schemas.external_connection import (
    ExternalConnectionCreate,
)

from app.schemas.external_execution import (
    ExternalExecutionCreate,
)

from app.services.endpoint_security_service import (
    EndpointSecurityError,
    validate_endpoint_url,
)

from app.services.external_http_service import (
    ExternalHTTPResult,
    execute_external_question,
)

from app.services.external_trace_persistence_service import (
    persist_execution_traces,
)

logger = logging.getLogger(__name__)


class ExecutionValidationError(ValueError):

    def __init__(
        self,
        message: str,
        status_code: int = 422,
    ):

        super().__init__(message)

        self.status_code = status_code


def utc_now():

    return datetime.now(timezone.utc)


def determine_execution_status(
    total_count: int,
    successful_count: int,
    failed_count: int,
) -> str:

    if (
        total_count < 0
        or successful_count < 0
        or failed_count < 0
    ):

        raise ValueError(
            "Execution counts cannot be negative"
        )

    if (
        successful_count + failed_count
        != total_count
    ):

        raise ValueError(
            "Execution counts are inconsistent"
        )

    if total_count == 0:

        return "failed"

    if successful_count == total_count:

        return "completed"

    if successful_count == 0:

        return "failed"

    return "partially_completed"


def build_connection_configuration(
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


def load_execution(
    db: Session,
    execution_id: int,
) -> ExternalExecution:

    statement = (
        select(ExternalExecution)
        .options(
            selectinload(
                ExternalExecution.results
            )
        )
        .where(
            ExternalExecution.id == execution_id
        )
        .execution_options(
            populate_existing=True
        )
    )

    execution = db.scalar(statement)

    if execution is None:

        raise ExecutionValidationError(
            "External execution not found",
            status_code=404,
        )

    return execution


def prepare_execution(
    db: Session,
    request: ExternalExecutionCreate,
):

    connection = db.get(
        ExternalConnection,
        request.connection_id,
    )

    if connection is None:

        raise ExecutionValidationError(
            "External connection not found",
            status_code=404,
        )

    dataset = db.get(
        EvaluationDataset,
        request.dataset_id,
    )

    if dataset is None:

        raise ExecutionValidationError(
            "Dataset not found",
            status_code=404,
        )

    if connection.project_id != dataset.project_id:

        raise ExecutionValidationError(
            "Connection and dataset must belong "
            "to the same project"
        )

    project = db.get(
        Project,
        connection.project_id,
    )

    if project is None:

        raise ExecutionValidationError(
            "Project not found",
            status_code=404,
        )

    configuration = (
        build_connection_configuration(
            connection
        )
    )

    try:

        validate_endpoint_url(
            configuration.endpoint_url
        )

    except EndpointSecurityError as error:

        raise ExecutionValidationError(
            str(error)
        ) from error

    statement = (
        select(EvaluationExample)
        .where(
            EvaluationExample.dataset_id
            == dataset.id
        )
        .order_by(
            EvaluationExample.id.asc()
        )
        .limit(
            request.max_questions
        )
    )

    examples = db.scalars(statement).all()

    if not examples:

        raise ExecutionValidationError(
            "Cannot execute an empty dataset"
        )

    benchmark_examples = []

    for example in examples:

        if (
            not example.question.strip()
            or len(example.question) > 10000
        ):

            raise ExecutionValidationError(
                f"Example {example.id} has "
                "an invalid question"
            )

        if not example.reference_answer.strip():

            raise ExecutionValidationError(
                f"Example {example.id} has "
                "an empty reference answer"
            )

        if any(
            not isinstance(value, str)
            or not value.strip()
            for value in example.relevant_context_ids
        ):

            raise ExecutionValidationError(
                f"Example {example.id} has "
                "invalid relevance labels"
            )

        benchmark_examples.append(
            {
                "example_id": example.id,
                "question": example.question,
                "reference_answer": (
                    example.reference_answer
                ),
                "relevant_context_ids": deepcopy(
                    example.relevant_context_ids
                ),
            }
        )

    snapshot = {
        "snapshot_version": 1,
        "execution_strategy": "sequential",
        "selection_strategy": "example_id_ascending",
        "source_name": request.source_name,
        "connection_id": connection.id,
        "connection": configuration.model_dump(
            mode="json"
        ),
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "project_id": dataset.project_id,
        },
        "requested_max_questions": (
            request.max_questions
        ),
        "selected_example_ids": [
            example["example_id"]
            for example in benchmark_examples
        ],
        "benchmark_examples": deepcopy(
            benchmark_examples
        ),
    }

    execution = ExternalExecution(
        project_id=connection.project_id,
        connection_id=connection.id,
        dataset_id=dataset.id,
        status="pending",
        total_count=len(benchmark_examples),
        completed_count=0,
        successful_count=0,
        failed_count=0,
        configuration_snapshot=snapshot,
    )

    try:

        db.add(execution)
        db.commit()
        db.refresh(execution)

    except Exception:

        db.rollback()
        raise

    return (
        execution.id,
        configuration,
        benchmark_examples,
    )


def persist_execution_result(
    db: Session,
    execution_id: int,
    example: dict,
    result: ExternalHTTPResult,
):

    execution = db.get(
        ExternalExecution,
        execution_id,
    )

    if execution is None:

        raise RuntimeError(
            "Execution record disappeared"
        )

    success = (
        result.success
        and result.trace is not None
    )

    error_code = result.error_code
    error_message = result.error_message

    if not success and error_code is None:

        error_code = "invalid_connector_result"

        error_message = (
            "Connector did not return a valid trace"
        )

    normalized_trace = (
        result.trace.model_dump(mode="json")
        if success
        else None
    )

    execution_result = ExternalExecutionResult(
        execution_id=execution_id,
        example_id=example["example_id"],
        question=example["question"],
        status="success" if success else "failed",
        http_status_code=result.http_status_code,
        request_duration_seconds=(
            result.request_duration_seconds
        ),
        normalized_trace=normalized_trace,
        error_code=None if success else error_code,
        error_message=(
            None if success else error_message
        ),
    )

    db.add(execution_result)

    execution.completed_count += 1

    if success:

        execution.successful_count += 1

    else:

        execution.failed_count += 1

    db.commit()


def run_external_execution(
    db: Session,
    request: ExternalExecutionCreate,
) -> ExternalExecution:

    (
        execution_id,
        configuration,
        benchmark_examples,
    ) = prepare_execution(
        db,
        request,
    )

    try:

        execution = db.get(
            ExternalExecution,
            execution_id,
        )

        execution.status = "running"
        execution.started_at = utc_now()

        db.commit()

        for example in benchmark_examples:

            db.rollback()

            try:

                result = execute_external_question(
                    connection=configuration,
                    question=example["question"],
                    reference_answer=(
                        example["reference_answer"]
                    ),
                    relevant_context_ids=(
                        example["relevant_context_ids"]
                    ),
                )

            except Exception:

                logger.exception(
                    "Unexpected connector error "
                    "during execution %s",
                    execution_id,
                )

                result = ExternalHTTPResult(
                    success=False,
                    error_code="unexpected_connector_error",
                    error_message=(
                        "Unexpected external connector failure"
                    ),
                )

            persist_execution_result(
                db=db,
                execution_id=execution_id,
                example=example,
                result=result,
            )

        execution = db.get(
            ExternalExecution,
            execution_id,
        )

        execution.status = (
            determine_execution_status(
                total_count=execution.total_count,
                successful_count=(
                    execution.successful_count
                ),
                failed_count=execution.failed_count,
            )
        )

        execution.completed_at = utc_now()

        if execution.successful_count == 0:

            execution.error_message = (
                "All benchmark requests failed"
            )

        db.commit()

    except Exception:

        db.rollback()

        logger.exception(
            "External benchmark execution %s failed",
            execution_id,
        )

        execution = db.get(
            ExternalExecution,
            execution_id,
        )

        if execution is None:

            raise

        execution.status = "failed"

        execution.error_message = (
            "Execution terminated due to an "
            "internal processing failure"
        )

        execution.completed_at = utc_now()

        db.commit()

        execution = load_execution(
        db,
        execution_id,
    )

    if execution.status == "completed":

        try:

            persist_execution_traces(
                db=db,
                execution_id=execution_id,
            )

        except Exception:

            db.rollback()

            logger.exception(
                "Automatic trace persistence failed "
                "for execution %s",
                execution_id,
            )

            execution = db.get(
                ExternalExecution,
                execution_id,
            )

            if execution is None:

                raise RuntimeError(
                    "Execution record disappeared"
                )

            if execution.external_run_id is None:

                execution.error_message = (
                    "Benchmark completed, but automatic "
                    "trace persistence failed. "
                    "Retry trace persistence."
                )

                db.commit()

    return load_execution(
        db,
        execution_id,
    )
