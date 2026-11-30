
from copy import deepcopy

from pydantic import ValidationError

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.models.external_execution import (
    ExternalExecution,
)

from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)

from app.schemas.external_rag import (
    ExternalRAGTrace,
)


class TracePersistenceError(ValueError):

    def __init__(
        self,
        message: str,
        status_code: int = 409,
    ):

        super().__init__(message)

        self.status_code = status_code


def validate_execution_eligibility(
    execution: ExternalExecution,
):

    if execution.status != "completed":

        raise TracePersistenceError(
            "Only completed executions "
            "can be promoted"
        )

    if execution.total_count < 1:

        raise TracePersistenceError(
            "Execution contains no benchmark questions"
        )

    if (
        execution.completed_count
        != execution.total_count
        or execution.successful_count
        != execution.total_count
        or execution.failed_count != 0
    ):

        raise TracePersistenceError(
            "Execution counters are inconsistent"
        )

    if (
        len(execution.results)
        != execution.total_count
    ):

        raise TracePersistenceError(
            "Stored result count does not "
            "match execution count"
        )

    if any(
        result.status != "success"
        for result in execution.results
    ):

        raise TracePersistenceError(
            "Execution contains unsuccessful results"
        )


def validate_benchmark_snapshot(
    execution: ExternalExecution,
) -> dict:

    snapshot = execution.configuration_snapshot

    if not isinstance(snapshot, dict):

        raise TracePersistenceError(
            "Invalid execution configuration snapshot"
        )

    selected_ids = snapshot.get(
        "selected_example_ids"
    )

    benchmark_examples = snapshot.get(
        "benchmark_examples"
    )

    if (
        not isinstance(selected_ids, list)
        or not isinstance(benchmark_examples, list)
    ):

        raise TracePersistenceError(
            "Benchmark snapshot is missing"
        )

    if (
        len(selected_ids) != execution.total_count
        or len(benchmark_examples)
        != execution.total_count
    ):

        raise TracePersistenceError(
            "Benchmark snapshot count mismatch"
        )

    if any(
        type(example_id) is not int
        or example_id <= 0
        for example_id in selected_ids
    ):

        raise TracePersistenceError(
            "Invalid selected example IDs"
        )

    if len(set(selected_ids)) != len(selected_ids):

        raise TracePersistenceError(
            "Duplicate benchmark example IDs"
        )

    benchmark_map = {}

    for example in benchmark_examples:

        if not isinstance(example, dict):

            raise TracePersistenceError(
                "Invalid benchmark example"
            )

        example_id = example.get(
            "example_id"
        )

        if (
            type(example_id) is not int
            or example_id <= 0
            or example_id in benchmark_map
        ):

            raise TracePersistenceError(
                "Invalid benchmark example ID"
            )

        if not all(
            field in example
            for field in (
                "question",
                "reference_answer",
                "relevant_context_ids",
            )
        ):

            raise TracePersistenceError(
                "Benchmark ground truth is missing"
            )

        benchmark_map[example_id] = example

    if set(benchmark_map) != set(selected_ids):

        raise TracePersistenceError(
            "Benchmark snapshot IDs do not match"
        )

    result_ids = [
        result.example_id
        for result in execution.results
    ]

    if result_ids != selected_ids:

        raise TracePersistenceError(
            "Execution result IDs or order "
            "do not match the benchmark"
        )

    return benchmark_map


def validate_normalized_trace(
    result,
    benchmark_example: dict,
) -> ExternalRAGTrace:

    if result.normalized_trace is None:

        raise TracePersistenceError(
            f"Result {result.id} has no normalized trace"
        )

    try:

        trace = ExternalRAGTrace.model_validate(
            result.normalized_trace
        )

    except ValidationError as error:

        raise TracePersistenceError(
            f"Result {result.id} contains "
            "an invalid normalized trace"
        ) from error

    if (
        trace.question != result.question
        or trace.question
        != benchmark_example["question"]
    ):

        raise TracePersistenceError(
            f"Question mismatch in result {result.id}"
        )

    if (
        trace.reference_answer
        != benchmark_example["reference_answer"]
    ):

        raise TracePersistenceError(
            f"Reference answer mismatch "
            f"in result {result.id}"
        )

    if (
        trace.relevant_context_ids
        != benchmark_example["relevant_context_ids"]
    ):

        raise TracePersistenceError(
            f"Relevance label mismatch "
            f"in result {result.id}"
        )

    return trace


def build_trace_record(
    execution: ExternalExecution,
    result,
    trace: ExternalRAGTrace,
) -> ExternalRAGTraceRecord:

    metadata = deepcopy(
        trace.metadata
    )

    metadata.update(
        {
            "collection_method": "live_http",
            "execution_id": execution.id,
            "execution_result_id": result.id,
            "connection_id": execution.connection_id,
            "dataset_id": execution.dataset_id,
            "example_id": result.example_id,
            "http_status_code": result.http_status_code,
            "request_duration_seconds": (
                result.request_duration_seconds
            ),
        }
    )

    return ExternalRAGTraceRecord(
        question=trace.question,
        generated_answer=trace.generated_answer,
        reference_answer=trace.reference_answer,
        retrieved_contexts=(
            [
                context.model_dump(mode="json")
                for context in trace.retrieved_contexts
            ]
            if trace.retrieved_contexts is not None
            else None
        ),
        citation_ids=deepcopy(
            trace.citation_ids
        ),
        relevant_context_ids=deepcopy(
            trace.relevant_context_ids
        ),
        generation_time_seconds=(
            trace.generation_time_seconds
        ),
        trace_metadata=metadata,
    )


def persist_execution_traces(
    db: Session,
    execution_id: int,
) -> ExternalRAGRun:

    # This service owns its database transaction.
    # Call only after previous changes are committed.

    if db.new or db.dirty or db.deleted:

        raise RuntimeError(
            "Trace persistence requires a clean session"
        )

    db.rollback()

    try:

        # SQLite write transaction serialization.
        # Acquire the write lock before checking
        # whether the execution was already promoted.

        db.execute(
            text("BEGIN IMMEDIATE")
        )

        statement = (
            select(ExternalExecution)
            .options(
                selectinload(
                    ExternalExecution.results
                )
            )
            .where(
                ExternalExecution.id
                == execution_id
            )
            .execution_options(
                populate_existing=True
            )
        )

        execution = db.scalar(statement)

        if execution is None:

            raise TracePersistenceError(
                "External execution not found",
                status_code=404,
            )

        if execution.external_run_id is not None:

            existing_run = db.get(
                ExternalRAGRun,
                execution.external_run_id,
            )

            if existing_run is None:

                raise TracePersistenceError(
                    "Linked external run is missing"
                )

            if (
                existing_run.project_id
                != execution.project_id
                or existing_run.source_type
                != "live_http"
                or existing_run.source_metadata.get(
                    "execution_id"
                ) != execution.id
            ):

                raise TracePersistenceError(
                    "Linked external run is inconsistent"
                )

            db.commit()

            return existing_run

        validate_execution_eligibility(
            execution
        )

        benchmark_map = (
            validate_benchmark_snapshot(
                execution
            )
        )

        snapshot = (
            execution.configuration_snapshot
        )

        source_name = snapshot.get(
            "source_name"
        )

        if (
            not isinstance(source_name, str)
            or not source_name.strip()
            or len(source_name) > 150
        ):

            raise TracePersistenceError(
                "Invalid external run source name"
            )

        records = []

        for result in execution.results:

            benchmark_example = benchmark_map[
                result.example_id
            ]

            trace = validate_normalized_trace(
                result,
                benchmark_example,
            )

            records.append(
                build_trace_record(
                    execution,
                    result,
                    trace,
                )
            )

        run = ExternalRAGRun(
            project_id=execution.project_id,
            source_name=source_name,
            source_type="live_http",
            trace_count=len(records),
            source_metadata={
                "collection_method": "live_http",
                "persistence_version": 1,
                "execution_id": execution.id,
                "connection_id": execution.connection_id,
                "dataset_id": execution.dataset_id,
                "total_questions": execution.total_count,
                "successful_questions": (
                    execution.successful_count
                ),
                "failed_questions": execution.failed_count,
                "execution_coverage": (
                    execution.successful_count
                    / execution.total_count
                ),
                "selection_strategy": snapshot.get(
                    "selection_strategy"
                ),
                "selected_example_ids": deepcopy(
                    snapshot["selected_example_ids"]
                ),
                "requested_max_questions": snapshot.get(
                    "requested_max_questions"
                ),
            },
        )

        run.traces.extend(records)

        db.add(run)

        db.flush()

        execution.external_run_id = run.id

        # Clear any previous promotion error
        # after successful recovery.

        execution.error_message = None

        db.commit()

        return run

    except Exception:

        db.rollback()

        raise
