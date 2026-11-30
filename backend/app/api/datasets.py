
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
from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)
from app.schemas.dataset import (
    DatasetCreate,
    DatasetResponse,
    DatasetDetailResponse,
    ImportResponse,
)
from app.services.dataset_service import (
    MAX_UPLOAD_BYTES,
    parse_dataset_file,
)
from app.models.external_execution import (
    ExternalExecution,
)

router = APIRouter(
    prefix="/api/datasets",
    tags=["Datasets"],
)


@router.post(
    "/",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset(
    data: DatasetCreate,
    db: Session = Depends(get_db),
):
    project = db.get(Project, data.project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    dataset = EvaluationDataset(**data.model_dump())

    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    return dataset


@router.get(
    "/",
    response_model=list[DatasetResponse],
)
def list_datasets(
    project_id: int | None = None,
    db: Session = Depends(get_db),
):
    statement = select(EvaluationDataset)

    if project_id is not None:
        statement = statement.where(
            EvaluationDataset.project_id == project_id
        )

    statement = statement.order_by(
        EvaluationDataset.id.desc()
    )

    return db.scalars(statement).all()


@router.get(
    "/{dataset_id}",
    response_model=DatasetDetailResponse,
)
def get_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
):
    statement = (
        select(EvaluationDataset)
        .options(selectinload(EvaluationDataset.examples))
        .where(EvaluationDataset.id == dataset_id)
    )

    dataset = db.scalar(statement)

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    return dataset


@router.post(
    "/{dataset_id}/import",
    response_model=ImportResponse,
)
async def import_dataset(
    dataset_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    dataset = db.get(EvaluationDataset, dataset_id)

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)

    try:
        examples = parse_dataset_file(
            file.filename or "",
            content,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    for example in examples:
        db.add(
            EvaluationExample(
                dataset_id=dataset_id,
                **example.model_dump(),
            )
        )

    db.commit()

    return ImportResponse(
        dataset_id=dataset_id,
        imported_count=len(examples),
        message="Dataset imported successfully",
    )


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_dataset(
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

    existing_execution = db.scalar(
        select(ExternalExecution.id)
        .where(
            ExternalExecution.dataset_id
            == dataset_id
        )
        .limit(1)
    )

    if existing_execution is not None:

        raise HTTPException(
            status_code=409,
            detail=(
                "Dataset has external execution "
                "history and cannot be deleted"
            ),
        )

    try:

        db.delete(dataset)
        db.commit()

    except Exception:

        db.rollback()
        raise

    return None