
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)
from app.models.document import (
    Document,
    DocumentChunk,
)
from app.models.relevance import RelevanceLabel
from app.schemas.relevance import (
    LabelingDatasetResponse,
    RelevanceLabelRequest,
    RelevanceLabelResponse,
)


router = APIRouter(
    prefix="/api/relevance",
    tags=["Retrieval Relevance"],
)


def get_project_chunks(
    db: Session,
    project_id: int,
):
    return db.scalars(
        select(DocumentChunk)
        .join(
            Document,
            DocumentChunk.document_id == Document.id,
        )
        .where(Document.project_id == project_id)
        .order_by(
            DocumentChunk.document_id,
            DocumentChunk.chunk_index,
        )
    ).all()


@router.get(
    "/datasets/{dataset_id}",
    response_model=LabelingDatasetResponse,
)
def get_labeling_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
):
    dataset = db.get(
        EvaluationDataset,
        dataset_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    examples = db.scalars(
        select(EvaluationExample)
        .where(
            EvaluationExample.dataset_id == dataset_id
        )
        .order_by(EvaluationExample.id)
    ).all()

    chunks = get_project_chunks(
        db,
        dataset.project_id,
    )

    chunk_data = [
        {
            "vector_id": f"chunk_{chunk.id}",
            "chunk_id": chunk.id,
            "document_id": chunk.document_id,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
        }
        for chunk in chunks
    ]

    current_ids = {
        item["vector_id"]
        for item in chunk_data
    }

    labels = db.scalars(
        select(RelevanceLabel)
        .where(
            RelevanceLabel.example_id.in_(
                [example.id for example in examples]
            )
        )
    ).all() if examples else []

    labels_by_example = {
        label.example_id: label
        for label in labels
    }

    result = []

    for example in examples:
        label = labels_by_example.get(example.id)

        labels_current = (
            label is not None
            and label.project_id == dataset.project_id
            and set(label.reviewed_chunk_ids)
            == current_ids
        )

        result.append(
            {
                "example_id": example.id,
                "question": example.question,
                "reference_answer": (
                    example.reference_answer
                ),
                "chunks": chunk_data,
                "relevant_chunk_ids": (
                    label.relevant_chunk_ids
                    if label is not None else []
                ),
                "labels_current": labels_current,
                "labels_saved": label is not None,
            }
        )

    return {
        "dataset_id": dataset.id,
        "project_id": dataset.project_id,
        "examples": result,
    }


@router.put(
    "/examples/{example_id}",
    response_model=RelevanceLabelResponse,
)
def save_relevance_labels(
    example_id: int,
    payload: RelevanceLabelRequest,
    db: Session = Depends(get_db),
):
    example = db.get(
        EvaluationExample,
        example_id,
    )

    if example is None:
        raise HTTPException(
            status_code=404,
            detail="Example not found",
        )

    dataset = db.get(
        EvaluationDataset,
        example.dataset_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    chunks = get_project_chunks(
        db,
        dataset.project_id,
    )

    valid_ids = {
        f"chunk_{chunk.id}"
        for chunk in chunks
    }

    reviewed_ids = payload.reviewed_chunk_ids
    relevant_ids = payload.relevant_chunk_ids

    if (
        len(reviewed_ids) != len(set(reviewed_ids))
        or set(reviewed_ids) != valid_ids
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "You must review the complete current "
                "document chunk set before saving."
            ),
        )

    if (
        len(relevant_ids) != len(set(relevant_ids))
        or not set(relevant_ids).issubset(valid_ids)
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid relevant chunk IDs",
        )

    label = db.scalar(
        select(RelevanceLabel)
        .where(
            RelevanceLabel.example_id == example_id
        )
    )

    if label is None:
        label = RelevanceLabel(
            example_id=example_id,
            project_id=dataset.project_id,
            relevant_chunk_ids=relevant_ids,
            reviewed_chunk_ids=reviewed_ids,
        )
        db.add(label)
    else:
        label.project_id = dataset.project_id
        label.relevant_chunk_ids = relevant_ids
        label.reviewed_chunk_ids = reviewed_ids

    db.commit()
    db.refresh(label)

    return label
