
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db

from app.models.project import Project

from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)

from app.services.external_rag_service import (
    MAX_EXTERNAL_UPLOAD_BYTES,
    parse_external_rag_file,
)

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


router = APIRouter(
    prefix="/api/external-rag",
    tags=["External RAG"],
)


def serialize_run(run: ExternalRAGRun) -> dict:

    return {
        "id": run.id,
        "project_id": run.project_id,
        "source_name": run.source_name,
        "source_type": run.source_type,
        "trace_count": run.trace_count,
        "source_metadata": run.source_metadata,
        "created_at": run.created_at.isoformat(),
    }


def serialize_trace(
    trace: ExternalRAGTraceRecord,
) -> dict:

    return {
        "id": trace.id,
        "run_id": trace.run_id,
        "question": trace.question,
        "generated_answer": trace.generated_answer,
        "reference_answer": trace.reference_answer,
        "retrieved_contexts": trace.retrieved_contexts,
        "citation_ids": trace.citation_ids,
        "relevant_context_ids": trace.relevant_context_ids,
        "generation_time_seconds": (
            trace.generation_time_seconds
        ),
        "metadata": trace.trace_metadata,
    }


@router.post(
    "/runs/import",
    status_code=status.HTTP_201_CREATED,
)
async def import_external_rag(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):

    if project_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Project ID must be positive",
        )

    project = db.get(Project, project_id)

    if project is None:

        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    content = await file.read(
        MAX_EXTERNAL_UPLOAD_BYTES + 1
    )

    try:

        payload = parse_external_rag_file(
            file.filename or "",
            content,
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    extension = (
        (file.filename or "")
        .lower()
        .rsplit(".", 1)[-1]
    )

    run = ExternalRAGRun(
        project_id=project_id,
        source_name=payload.source_name,
        source_type=extension,
        trace_count=len(payload.traces),
        source_metadata=payload.metadata,
    )

    for trace in payload.traces:

        run.traces.append(
            ExternalRAGTraceRecord(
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
                citation_ids=trace.citation_ids,
                relevant_context_ids=(
                    trace.relevant_context_ids
                ),
                generation_time_seconds=(
                    trace.generation_time_seconds
                ),
                trace_metadata=trace.metadata,
            )
        )

    try:

        db.add(run)
        db.commit()
        db.refresh(run)

    except Exception:

        db.rollback()
        raise

    return {
        **serialize_run(run),
        "imported_count": len(payload.traces),
        "message": "External RAG traces imported successfully",
    }


@router.get("/runs")
def list_external_rag_runs(
    project_id: int | None = None,
    db: Session = Depends(get_db),
):

    statement = select(ExternalRAGRun)

    if project_id is not None:

        if project_id <= 0:

            raise HTTPException(
                status_code=422,
                detail="Project ID must be positive",
            )

        statement = statement.where(
            ExternalRAGRun.project_id == project_id
        )

    statement = statement.order_by(
        ExternalRAGRun.id.desc()
    )

    runs = db.scalars(statement).all()

    return [
        serialize_run(run)
        for run in runs
    ]


@router.get("/runs/{run_id}")
def get_external_rag_run(
    run_id: int,
    db: Session = Depends(get_db),
):

    statement = (
        select(ExternalRAGRun)
        .options(
            selectinload(ExternalRAGRun.traces)
        )
        .where(ExternalRAGRun.id == run_id)
    )

    run = db.scalar(statement)

    if run is None:

        raise HTTPException(
            status_code=404,
            detail="External RAG run not found",
        )

    return {
        **serialize_run(run),
        "traces": [
            serialize_trace(trace)
            for trace in run.traces
        ],
    }


@router.post("/runs/{run_id}/evaluate")
def evaluate_external_rag_run(
    run_id: int,
    k: int = 3,
    include_semantic: bool = False,
    include_faithfulness: bool = False,
    include_diagnosis: bool = False,
    db: Session = Depends(get_db),
    include_advice: bool = False,
):

    if k < 1:

        raise HTTPException(
            status_code=422,
            detail="k must be at least 1",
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

        raise HTTPException(
            status_code=404,
            detail="External RAG run not found",
        )

    results = []
    diagnoses = []

    for trace in run.traces:

        evaluated = evaluate_external_trace(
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

            diagnosis = diagnose_external_trace(
                trace,
                evaluated,
            )

            if include_diagnosis:

                result["diagnosis"] = diagnosis

                diagnoses.append(diagnosis)

            if include_advice:

                improvement_plan = (
                    generate_unified_improvement_plan(
                        diagnosis=diagnosis,
                        metrics=evaluated,
                    )
                )

                result["improvement_plan"] = (
                    improvement_plan
                )

        results.append(result)

    response = {
        "run_id": run.id,
        "project_id": run.project_id,
        "source_name": run.source_name,
        "k": k,
        "include_semantic": include_semantic,
        "include_faithfulness": include_faithfulness,
        "include_diagnosis": include_diagnosis,
        "include_advice": include_advice,
        "trace_count": len(results),
        "summary": summarize_external_results(
            [item["metrics"] for item in results]
        ),
        "faithfulness_summary": (
            summarize_faithfulness_reliability(
                results
            )
        ),
        "results": results,
    }

    if include_diagnosis:
        response["diagnosis_summary"] = (
            summarize_external_diagnoses(diagnoses)
        )

    if include_advice:
        response["run_improvement_plan"] = (
            generate_run_improvement_plan(results)
        )

    report = save_assessment_snapshot(
        db=db,
        report_type="evaluation",
        payload=response,
    )

    return {
        **response,
        "report_id": report.id,
    }

from app.schemas.external_comparison import (
    ExternalComparisonRequest,
)

from app.services.external_comparison_service import (
    compare_external_runs,
)


@router.post("/compare")
def compare_external_rag_runs(
    request: ExternalComparisonRequest,
    db: Session = Depends(get_db),
):

    baseline_statement = (
        select(ExternalRAGRun)
        .options(
            selectinload(
                ExternalRAGRun.traces
            )
        )
        .where(
            ExternalRAGRun.id
            == request.baseline_run_id
        )
    )

    baseline_run = db.scalar(
        baseline_statement
    )

    if baseline_run is None:

        raise HTTPException(
            status_code=404,
            detail="Baseline external RAG run not found",
        )

    optimized_statement = (
        select(ExternalRAGRun)
        .options(
            selectinload(
                ExternalRAGRun.traces
            )
        )
        .where(
            ExternalRAGRun.id
            == request.optimized_run_id
        )
    )

    optimized_run = db.scalar(
        optimized_statement
    )

    if optimized_run is None:

        raise HTTPException(
            status_code=404,
            detail="Optimized external RAG run not found",
        )

    if (
        baseline_run.project_id
        != optimized_run.project_id
    ):

        raise HTTPException(
            status_code=422,
            detail=(
                "Both runs must belong "
                "to the same project"
            ),
        )

    if (
        not baseline_run.traces
        or not optimized_run.traces
    ):

        raise HTTPException(
            status_code=422,
            detail=(
                "Both runs must contain "
                "at least one trace"
            ),
        )

    response = compare_external_runs(
        baseline_run=baseline_run,
        optimized_run=optimized_run,
        k=request.k,
        include_semantic=request.include_semantic,
        include_faithfulness=request.include_faithfulness,
    )

    report = save_assessment_snapshot(
        db=db,
        report_type="comparison",
        payload=response,
    )

    return {
        **response,
        "report_id": report.id,
    }

from app.schemas.readiness import (
    ReadinessRequest,
)

from app.services.deployment_readiness_service import (
    assess_external_run_readiness,
)


@router.post("/runs/{run_id}/readiness")
def assess_external_rag_readiness(
    run_id: int,
    request: ReadinessRequest,
    db: Session = Depends(get_db),
):
    run = db.get(ExternalRAGRun, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="External RAG run not found",
        )

    if not run.traces:
        raise HTTPException(
            status_code=422,
            detail="External RAG run contains no traces",
        )

    response = assess_external_run_readiness(
        run=run,
        request=request,
    )

    report = save_assessment_snapshot(
        db=db,
        report_type="readiness",
        payload=response,
    )

    return {
        **response,
        "report_id": report.id,
    }