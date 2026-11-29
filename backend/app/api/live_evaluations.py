
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db

from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)

from app.models.document import (
    Document,
    DocumentChunk,
)

from app.models.live_evaluation import (
    LiveEvaluationRun,
    LiveEvaluationResult,
)

from app.models.relevance import RelevanceLabel

from app.schemas.live_evaluation import (
    LiveEvaluationRequest,
    LiveEvaluationRunResponse,
    LiveEvaluationRunDetailResponse,
)

from app.services.vector_service import VectorService

from app.services.rag_service import (
    RAGGenerationError,
    OLLAMA_MODEL,
)

from app.services.faithfulness_service import (
    FaithfulnessError,
)

from app.services.live_evaluation_service import (
    evaluate_live_question,
    summarize_live_results,
)


router = APIRouter(
    prefix="/api/live-evaluations",
    tags=["Live RAG Evaluations"],
)


# ============================================
# RUN LIVE RAG EVALUATION
# ============================================

@router.post(
    "/run",
    response_model=LiveEvaluationRunResponse,
    status_code=201,
)
def run_live_evaluation(
    payload: LiveEvaluationRequest,
    db: Session = Depends(get_db),
):
    # ----------------------------------------
    # VALIDATE DATASET
    # ----------------------------------------

    dataset = db.get(
        EvaluationDataset,
        payload.dataset_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    # ----------------------------------------
    # LOAD BENCHMARK EXAMPLES
    # ----------------------------------------

    examples = db.scalars(
        select(EvaluationExample)
        .where(
            EvaluationExample.dataset_id == dataset.id
        )
        .order_by(EvaluationExample.id)
    ).all()

    if not examples:
        raise HTTPException(
            status_code=400,
            detail="Dataset has no evaluation examples",
        )

    # ----------------------------------------
    # VALIDATE REQUEST-PROVIDED LABEL IDS
    # ----------------------------------------

    example_ids = {
        str(example.id)
        for example in examples
    }

    unknown_example_ids = (
        set(payload.relevant_chunk_ids)
        - example_ids
    )

    if unknown_example_ids:
        raise HTTPException(
            status_code=422,
            detail=(
                "Unknown example IDs in relevance labels: "
                + ", ".join(
                    sorted(unknown_example_ids)
                )
            ),
        )

    # ----------------------------------------
    # LOAD PROJECT DOCUMENT CHUNKS
    # ----------------------------------------

    current_chunks = db.scalars(
        select(DocumentChunk)
        .join(
            Document,
            DocumentChunk.document_id == Document.id,
        )
        .where(
            Document.project_id == dataset.project_id
        )
    ).all()

    current_ids = {
        f"chunk_{chunk.id}"
        for chunk in current_chunks
    }

    if not current_ids:
        raise HTTPException(
            status_code=400,
            detail=(
                "No document chunks found for this project. "
                "Upload and index documents first."
            ),
        )

    # ----------------------------------------
    # LOAD SAVED HUMAN RELEVANCE LABELS
    # ----------------------------------------

    saved_labels = db.scalars(
        select(RelevanceLabel)
        .where(
            RelevanceLabel.example_id.in_(
                [example.id for example in examples]
            )
        )
    ).all()

    labels_by_example = {
        label.example_id: label
        for label in saved_labels
    }

    effective_labels: dict[
        int, list[str] | None
    ] = {}

    for example in examples:
        key = str(example.id)

        # Request-provided labels override
        # saved human relevance labels.
        if key in payload.relevant_chunk_ids:
            requested = payload.relevant_chunk_ids[key]

            if (
                not requested
                or len(requested) != len(set(requested))
                or not set(requested).issubset(current_ids)
            ):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"Invalid relevant chunk labels "
                        f"for example {example.id}."
                    ),
                )

            effective_labels[example.id] = requested
            continue

        label = labels_by_example.get(example.id)

        if label is None:
            effective_labels[example.id] = None
            continue

        # Only use saved labels if they match
        # the current project and chunk set.
        labels_current = (
            label.project_id == dataset.project_id
            and set(label.reviewed_chunk_ids)
            == current_ids
        )

        if not labels_current:
            effective_labels[example.id] = None
            continue

        # Existing retrieval metric functions
        # treat None as unavailable ground truth.
        effective_labels[example.id] = (
            label.relevant_chunk_ids or None
        )

    # ----------------------------------------
    # INITIALIZE VECTOR RETRIEVAL
    # ----------------------------------------

    vector_service = VectorService()

    evaluated = []

    # ----------------------------------------
    # EXECUTE ADVANCED RAG EVALUATION
    # ----------------------------------------

    try:
        for example in examples:
            result = evaluate_live_question(
                example=example,
                project_id=dataset.project_id,
                k=payload.k,
                vector_service=vector_service,
                relevant_ids=effective_labels[
                    example.id
                ],
                advanced_metrics=True,
            )

            evaluated.append(result)

    except RAGGenerationError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                f"RAG generation failed: {exc}"
            ),
        ) from exc

    except FaithfulnessError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Faithfulness evaluation failed: {exc}"
            ),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    # ----------------------------------------
    # CALCULATE SUMMARY METRICS
    # ----------------------------------------

    summary = summarize_live_results(
        evaluated
    )

    # ----------------------------------------
    # CREATE EVALUATION RUN
    # ----------------------------------------

    run = LiveEvaluationRun(
        dataset_id=dataset.id,
        project_id=dataset.project_id,
        k=payload.k,
        model=OLLAMA_MODEL,
        example_count=len(evaluated),
        summary=summary,
    )

    db.add(run)
    db.flush()

    # ----------------------------------------
    # SAVE QUESTION-LEVEL RESULTS
    # ----------------------------------------

    for example, result in zip(
        examples,
        evaluated,
    ):
        record = LiveEvaluationResult(
            run_id=run.id,
            example_id=example.id,

            question=example.question,

            reference_answer=(
                example.reference_answer
            ),

            generated_answer=(
                result["generated_answer"]
            ),

            retrieved_contexts=(
                result["retrieved_contexts"]
            ),

            citation_ids=(
                result["citation_ids"]
            ),

            relevant_context_ids=(
                result["relevant_context_ids"]
            ),

            precision_at_k=(
                result["precision_at_k"]
            ),

            recall_at_k=(
                result["recall_at_k"]
            ),

            reciprocal_rank=(
                result["reciprocal_rank"]
            ),

            exact_match=(
                result["exact_match"]
            ),

            citation_validity=(
                result["citation_validity"]
            ),

            generation_time_seconds=(
                result["generation_time_seconds"]
            ),

            # --------------------------------
            # NEW ADVANCED METRICS
            # --------------------------------

            semantic_similarity=(
                result["semantic_similarity"]
            ),

            faithfulness_score=(
                result["faithfulness_score"]
            ),

            supported_claims=(
                result["supported_claims"]
            ),

            contradicted_claims=(
                result["contradicted_claims"]
            ),

            unverifiable_claims=(
                result["unverifiable_claims"]
            ),

            faithfulness_claims=(
                result["faithfulness_claims"]
            ),

            diagnosis=(
                result["diagnosis"]
            ),
        )

        db.add(record)

    # ----------------------------------------
    # COMMIT EVALUATION RESULTS
    # ----------------------------------------

    db.commit()
    db.refresh(run)

    return run


# ============================================
# LIST LIVE EVALUATION RUNS
# ============================================

@router.get(
    "/",
    response_model=list[LiveEvaluationRunResponse],
)
def list_live_evaluations(
    db: Session = Depends(get_db),
):
    runs = db.scalars(
        select(LiveEvaluationRun)
        .order_by(
            LiveEvaluationRun.created_at.desc(),
            LiveEvaluationRun.id.desc(),
        )
    ).all()

    return runs


# ============================================
# GET A LIVE EVALUATION RUN
# ============================================

@router.get(
    "/{run_id}",
    response_model=LiveEvaluationRunDetailResponse,
)
def get_live_evaluation(
    run_id: int,
    db: Session = Depends(get_db),
):
    run = db.scalar(
        select(LiveEvaluationRun)
        .options(
            selectinload(
                LiveEvaluationRun.results
            )
        )
        .where(
            LiveEvaluationRun.id == run_id
        )
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Live evaluation run not found",
        )

    return run


# ============================================
# DELETE A LIVE EVALUATION RUN
# ============================================

@router.delete(
    "/{run_id}",
    status_code=204,
)
def delete_live_evaluation(
    run_id: int,
    db: Session = Depends(get_db),
):
    run = db.get(
        LiveEvaluationRun,
        run_id,
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Live evaluation run not found",
        )

    db.delete(run)
    db.commit()

    return None
