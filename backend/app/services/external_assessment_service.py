
import logging

from sqlalchemy.orm import Session

from app.models.external_rag import ExternalRAGRun

from app.schemas.external_execution import (
    ExternalExecutionCreate,
)

from app.schemas.external_assessment import (
    ExternalAssessmentCreate,
    ExternalAssessmentOptions,
    ExternalAssessmentResponse,
)

from app.services.external_execution_service import (
    load_execution,
    run_external_execution,
)

from app.services.external_trace_persistence_service import (
    persist_execution_traces,
)

from app.services.external_evaluation_orchestration_service import (
    evaluate_external_run,
)


logger = logging.getLogger(__name__)


def calculate_execution_coverage(
    total_count: int,
    successful_count: int,
) -> float:

    if total_count <= 0:

        return 0.0

    return max(
        0.0,
        min(
            1.0,
            successful_count / total_count,
        ),
    )


def is_complete_execution(execution) -> bool:

    return (
        execution.status == "completed"
        and execution.total_count > 0
        and execution.completed_count
        == execution.total_count
        and execution.successful_count
        == execution.total_count
        and execution.failed_count == 0
    )


def collect_assessment_warnings(
    execution,
) -> list[str]:

    warnings = []

    snapshot = execution.configuration_snapshot

    examples = snapshot.get(
        "benchmark_examples",
        [],
    )

    ambiguous_count = sum(
        1
        for example in examples
        if not example.get("relevant_context_ids")
    )

    if ambiguous_count:

        warnings.append(
            f"{ambiguous_count} benchmark example(s) "
            "have missing or empty relevance labels. "
            "Retrieval metrics for these examples "
            "must not be treated as independently "
            "validated retrieval-quality evidence."
        )

    return warnings


def build_assessment_response(
    *,
    execution,
    options: ExternalAssessmentOptions,
    assessment_status: str,
    persistence_status: str,
    evaluation_status: str,
    evaluation: dict | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> ExternalAssessmentResponse:

    warnings = collect_assessment_warnings(
        execution
    )

    if evaluation is not None:

        evaluator_error_count = sum(
            1
            for result in evaluation.get(
                "results",
                [],
            )
            if result.get("evaluation_errors")
        )

        if evaluator_error_count:

            warnings.append(
                f"{evaluator_error_count} trace(s) "
                "contain evaluation errors. "
                "Review metric availability before "
                "interpreting the assessment."
            )

    return ExternalAssessmentResponse(
        assessment_status=assessment_status,
        execution_id=execution.id,
        project_id=execution.project_id,
        connection_id=execution.connection_id,
        dataset_id=execution.dataset_id,
        external_run_id=execution.external_run_id,
        report_id=(
            evaluation.get("report_id")
            if evaluation is not None
            else None
        ),
        execution_status=execution.status,
        persistence_status=persistence_status,
        evaluation_status=evaluation_status,
        total_count=execution.total_count,
        completed_count=execution.completed_count,
        successful_count=execution.successful_count,
        failed_count=execution.failed_count,
        execution_coverage=(
            calculate_execution_coverage(
                execution.total_count,
                execution.successful_count,
            )
        ),
        evaluation_options=options,
        evaluation=evaluation,
        warnings=warnings,
        error_code=error_code,
        error_message=error_message,
    )


def evaluate_existing_execution(
    *,
    db: Session,
    execution_id: int,
    options: ExternalAssessmentOptions,
    recover_persistence: bool = True,
) -> ExternalAssessmentResponse:

    execution = load_execution(
        db,
        execution_id,
    )

    if not is_complete_execution(execution):

        return build_assessment_response(
            execution=execution,
            options=options,
            assessment_status="blocked",
            persistence_status="blocked",
            evaluation_status="skipped",
            error_code="incomplete_benchmark",
            error_message=(
                "Only fully completed benchmarks "
                "can be automatically evaluated."
            ),
        )

    if execution.external_run_id is None:

        if not recover_persistence:

            return build_assessment_response(
                execution=execution,
                options=options,
                assessment_status="failed",
                persistence_status="failed",
                evaluation_status="skipped",
                error_code="trace_persistence_failed",
                error_message=(
                    "Benchmark completed, but traces "
                    "were not persisted. Retry evaluation "
                    "to recover the existing execution."
                ),
            )

        try:

            persist_execution_traces(
                db=db,
                execution_id=execution_id,
            )

            execution = load_execution(
                db,
                execution_id,
            )

        except Exception:

            db.rollback()

            logger.exception(
                "Trace recovery failed for execution %s",
                execution_id,
            )

            execution = load_execution(
                db,
                execution_id,
            )

            return build_assessment_response(
                execution=execution,
                options=options,
                assessment_status="failed",
                persistence_status="failed",
                evaluation_status="skipped",
                error_code="trace_persistence_failed",
                error_message=(
                    "Unable to persist existing traces. "
                    "Benchmark results remain available."
                ),
            )

    run_id = execution.external_run_id

    run = (
        db.get(ExternalRAGRun, run_id)
        if run_id is not None
        else None
    )

    if (
        run is None
        or run.project_id != execution.project_id
        or run.trace_count != execution.total_count
        or len(run.traces) != execution.total_count
    ):

        return build_assessment_response(
            execution=execution,
            options=options,
            assessment_status="failed",
            persistence_status="failed",
            evaluation_status="skipped",
            error_code="invalid_persisted_run",
            error_message=(
                "The persisted external run is missing "
                "or inconsistent with the benchmark."
            ),
        )

    metadata = {
        "assessment_version": 1,
        "assessment_type": "live_external",
        "execution_id": execution.id,
        "connection_id": execution.connection_id,
        "dataset_id": execution.dataset_id,
        "external_run_id": run_id,
        "total_count": execution.total_count,
        "successful_count": execution.successful_count,
        "failed_count": execution.failed_count,
        "execution_coverage": (
            calculate_execution_coverage(
                execution.total_count,
                execution.successful_count,
            )
        ),
        "evaluation_options": options.model_dump(
            mode="json"
        ),
        "warnings": collect_assessment_warnings(
            execution
        ),
    }

    try:

        evaluation = evaluate_external_run(
            db=db,
            run_id=run_id,
            **options.model_dump(),
            assessment_metadata=metadata,
        )

    except Exception:

        db.rollback()

        logger.exception(
            "Assessment evaluation failed "
            "for execution %s",
            execution_id,
        )

        execution = load_execution(
            db,
            execution_id,
        )

        return build_assessment_response(
            execution=execution,
            options=options,
            assessment_status="failed",
            persistence_status="completed",
            evaluation_status="failed",
            error_code="evaluation_failed",
            error_message=(
                "Evaluation could not be completed. "
                "Retry using the existing execution "
                "without repeating benchmark requests."
            ),
        )

    execution = load_execution(
        db,
        execution_id,
    )

    return build_assessment_response(
        execution=execution,
        options=options,
        assessment_status="completed",
        persistence_status="completed",
        evaluation_status="completed",
        evaluation=evaluation,
    )


def run_external_assessment(
    *,
    db: Session,
    request: ExternalAssessmentCreate,
) -> ExternalAssessmentResponse:

    execution_request = (
        ExternalExecutionCreate.model_validate(
            request.model_dump(
                exclude={"evaluation"}
            )
        )
    )

    execution = run_external_execution(
        db,
        execution_request,
    )

    return evaluate_existing_execution(
        db=db,
        execution_id=execution.id,
        options=request.evaluation,
        recover_persistence=False,
    )
