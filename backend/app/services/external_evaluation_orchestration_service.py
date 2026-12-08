
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.external_rag import ExternalRAGRun

from app.services.external_evaluation_service import (
    evaluate_external_trace,
    summarize_external_results,
    summarize_faithfulness_reliability,
)

from app.services.external_diagnosis_service import (
    diagnose_external_trace,
    summarize_external_diagnoses,
)

from app.services.unified_advisor_service import (
    generate_unified_improvement_plan,
)

from app.services.run_advisor_service import (
    generate_run_improvement_plan,
)

from app.services.assessment_snapshot_service import (
    save_assessment_snapshot,
)


class EvaluationOrchestrationError(ValueError):

    def __init__(
        self,
        message: str,
        status_code: int = 422,
    ):

        super().__init__(message)

        self.status_code = status_code


def evaluate_external_run(
    *,
    db: Session,
    run_id: int,
    k: int = 3,
    include_semantic: bool = False,
    include_faithfulness: bool = False,
    include_diagnosis: bool = False,
    include_advice: bool = False,
    assessment_metadata: dict | None = None,
    trace_evaluator=None,
    metric_summarizer=None,
    faithfulness_summarizer=None,
    trace_diagnoser=None,
    diagnosis_summarizer=None,
    trace_advisor=None,
    run_advisor=None,
    snapshot_saver=None,
) -> dict:

    if k < 1:

        raise EvaluationOrchestrationError(
            "k must be at least 1"
        )

    trace_evaluator = (
        trace_evaluator or evaluate_external_trace
    )

    metric_summarizer = (
        metric_summarizer or summarize_external_results
    )

    faithfulness_summarizer = (
        faithfulness_summarizer
        or summarize_faithfulness_reliability
    )

    trace_diagnoser = (
        trace_diagnoser or diagnose_external_trace
    )

    diagnosis_summarizer = (
        diagnosis_summarizer
        or summarize_external_diagnoses
    )

    trace_advisor = (
        trace_advisor
        or generate_unified_improvement_plan
    )

    run_advisor = (
        run_advisor or generate_run_improvement_plan
    )

    snapshot_saver = (
        snapshot_saver or save_assessment_snapshot
    )

    statement = (
        select(ExternalRAGRun)
        .options(
            selectinload(ExternalRAGRun.traces)
        )
        .where(ExternalRAGRun.id == run_id)
    )

    run = db.scalar(statement)

    if run is None:

        raise EvaluationOrchestrationError(
            "External RAG run not found",
            status_code=404,
        )

    results = []
    diagnoses = []

    for trace in run.traces:

        evaluated = trace_evaluator(
            trace,
            k=k,
            include_semantic=include_semantic,
            include_faithfulness=include_faithfulness,
        )

        metrics = {
            key: value
            for key, value in evaluated.items()
            if key not in (
                "faithfulness_details",
                "evaluation_errors",
                "faithfulness_reliability",
            )
        }

        result = {
            "trace_id": trace.id,
            "question": trace.question,
            "metrics": metrics,
            "faithfulness_details": evaluated[
                "faithfulness_details"
            ],
            "evaluation_errors": evaluated[
                "evaluation_errors"
            ],
            "faithfulness_reliability": evaluated[
                "faithfulness_reliability"
            ],
        }

        if include_diagnosis or include_advice:

            diagnosis = trace_diagnoser(
                trace,
                evaluated,
            )

            if include_diagnosis:

                result["diagnosis"] = diagnosis

                diagnoses.append(diagnosis)

            if include_advice:

                result["improvement_plan"] = (
                    trace_advisor(
                        diagnosis=diagnosis,
                        metrics=evaluated,
                    )
                )

        results.append(result)

    response = {
        "evaluator_version": "phase18_v1",
        "run_id": run.id,
        "project_id": run.project_id,
        "source_name": run.source_name,
        "k": k,
        "include_semantic": include_semantic,
        "include_faithfulness": include_faithfulness,
        "include_diagnosis": include_diagnosis,
        "include_advice": include_advice,
        "trace_count": len(results),
        "summary": metric_summarizer(
            [item["metrics"] for item in results]
        ),
        "faithfulness_summary": (
            faithfulness_summarizer(results)
        ),
        "results": results,
    }

    if include_diagnosis:

        response["diagnosis_summary"] = (
            diagnosis_summarizer(diagnoses)
        )

    if include_advice:

        response["run_improvement_plan"] = (
            run_advisor(results)
        )

    if assessment_metadata is not None:

        response["assessment_metadata"] = (
            assessment_metadata
        )

    report = snapshot_saver(
        db=db,
        report_type="evaluation",
        payload=response,
    )

    return {
        **response,
        "report_id": report.id,
    }
