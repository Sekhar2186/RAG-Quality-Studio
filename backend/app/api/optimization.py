
from io import BytesIO

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.project import Project
from app.models.dataset import EvaluationDataset
from app.models.live_evaluation import LiveEvaluationRun
from app.services.optimization_service import (
    compare_live_runs,
    group_runs_by_top_k,
)
from app.services.report_service import (
    generate_optimization_report,
)

router = APIRouter(
    prefix="/api/optimization",
    tags=["RAG Optimization"],
)


def get_selected_runs(
    db: Session,
    dataset_id: int,
    run_ids: list[int] | None,
):
    if run_ids is not None:
        if not run_ids:
            raise HTTPException(
                status_code=422,
                detail="At least one run ID is required.",
            )

        if len(run_ids) != len(set(run_ids)):
            raise HTTPException(
                status_code=422,
                detail="Duplicate run IDs are not allowed.",
            )

    statement = select(LiveEvaluationRun).where(
        LiveEvaluationRun.dataset_id == dataset_id
    )

    if run_ids is not None:
        statement = statement.where(
            LiveEvaluationRun.id.in_(run_ids)
        )

    statement = statement.order_by(
        LiveEvaluationRun.k,
        LiveEvaluationRun.id,
    )

    runs = db.scalars(statement).all()

    if not runs:
        raise HTTPException(
            status_code=404,
            detail="No matching live evaluation runs found.",
        )

    if run_ids is not None:
        found_ids = {run.id for run in runs}
        missing_ids = set(run_ids) - found_ids

        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Some selected runs were not found "
                    "in this dataset: "
                    + ", ".join(
                        str(run_id)
                        for run_id in sorted(missing_ids)
                    )
                ),
            )

    return runs


@router.get("/compare")
def compare_optimization_runs(
    dataset_id: int = Query(gt=0),
    run_ids: list[int] | None = Query(default=None),
    db: Session = Depends(get_db),
):
    runs = get_selected_runs(
        db,
        dataset_id,
        run_ids,
    )

    try:
        return compare_live_runs(runs)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


@router.get("/top-k-summary")
def get_top_k_summary(
    dataset_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    runs = db.scalars(
        select(LiveEvaluationRun)
        .where(
            LiveEvaluationRun.dataset_id == dataset_id
        )
        .order_by(
            LiveEvaluationRun.k,
            LiveEvaluationRun.id,
        )
    ).all()

    if not runs:
        raise HTTPException(
            status_code=404,
            detail="No live evaluation runs found.",
        )

    groups = group_runs_by_top_k(runs)

    return {
        "dataset_id": dataset_id,
        "total_runs": len(runs),
        "configurations": [
            {
                "k": k,
                "run_count": len(group),
                "run_ids": [
                    run.id for run in group
                ],
            }
            for k, group in groups.items()
        ],
    }


@router.get("/report")
def download_optimization_report(
    dataset_id: int = Query(gt=0),
    run_ids: list[int] | None = Query(default=None),
    db: Session = Depends(get_db),
):
    runs = get_selected_runs(
        db,
        dataset_id,
        run_ids,
    )

    try:
        comparison = compare_live_runs(runs)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    dataset = db.get(
        EvaluationDataset,
        dataset_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    project = db.get(
        Project,
        dataset.project_id,
    )

    project_name = (
        project.name
        if project is not None
        else f"Project #{dataset.project_id}"
    )

    try:
        pdf_bytes = generate_optimization_report(
            comparison=comparison,
            dataset_name=dataset.name,
            project_name=project_name,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to generate PDF report.",
        ) from exc

    filename = (
        f"rag_optimization_dataset_{dataset_id}.pdf"
    )

    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        },
    )
