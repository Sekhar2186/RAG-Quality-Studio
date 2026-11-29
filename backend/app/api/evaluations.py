
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db
from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)
from app.models.evaluation import (
    EvaluationRun,
    EvaluationResult,
)
from app.schemas.evaluation import (
    EvaluationRequest,
    EvaluationRunResponse,
    EvaluationRunDetailResponse,
)
from app.services.evaluation_service import (
    evaluate_example,
    summarize_results,
)


router = APIRouter(
    prefix="/api/evaluations",
    tags=["Evaluations"],
)


@router.post(
    "/run",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_evaluation(
    request: EvaluationRequest,
    db: Session = Depends(get_db),
):
    dataset = db.get(
        EvaluationDataset,
        request.dataset_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    examples = db.scalars(
        select(EvaluationExample)
        .where(
            EvaluationExample.dataset_id == request.dataset_id
        )
        .order_by(EvaluationExample.id)
    ).all()

    if not examples:
        raise HTTPException(
            status_code=422,
            detail="Cannot evaluate an empty dataset",
        )

    evaluated = [
        evaluate_example(example, request.k)
        for example in examples
    ]

    summary = summarize_results(evaluated)

    run = EvaluationRun(
        dataset_id=request.dataset_id,
        k=request.k,
        example_count=len(examples),
        summary=summary,
    )

    db.add(run)
    db.flush()

    for example, metrics in zip(examples, evaluated):
        db.add(
            EvaluationResult(
                run_id=run.id,
                example_id=example.id,
                **metrics,
            )
        )

    db.commit()
    db.refresh(run)

    return run


@router.get(
    "/",
    response_model=list[EvaluationRunResponse],
)
def list_evaluations(
    dataset_id: int | None = None,
    db: Session = Depends(get_db),
):
    statement = select(EvaluationRun)

    if dataset_id is not None:
        statement = statement.where(
            EvaluationRun.dataset_id == dataset_id
        )

    statement = statement.order_by(
        EvaluationRun.id.desc()
    )

    return db.scalars(statement).all()


@router.get(
    "/{run_id}",
    response_model=EvaluationRunDetailResponse,
)
def get_evaluation(
    run_id: int,
    db: Session = Depends(get_db),
):
    statement = (
        select(EvaluationRun)
        .options(selectinload(EvaluationRun.results))
        .where(EvaluationRun.id == run_id)
    )

    run = db.scalar(statement)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Evaluation run not found",
        )

    return run


@router.delete(
    "/{run_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_evaluation(
    run_id: int,
    db: Session = Depends(get_db),
):
    run = db.get(EvaluationRun, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Evaluation run not found",
        )

    db.delete(run)
    db.commit()

    return None
