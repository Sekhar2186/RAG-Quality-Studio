
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.database import get_db
from app.models.project import Project
from app.models.document import Document, DocumentChunk
from app.schemas.document import (
    DocumentResponse,
    DocumentDetailResponse,
)
from app.services.document_service import (
    MAX_FILE_SIZE,
    DocumentProcessingError,
    calculate_hash,
    chunk_text,
    extract_text,
)
from app.services.vector_service import VectorService


router = APIRouter(
    prefix="/api/documents",
    tags=["Documents"],
)


@router.post(
    "/upload",
    response_model=DocumentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    filename = file.filename or ""

    if not filename.lower().endswith((".pdf", ".txt")):
        raise HTTPException(
            status_code=422,
            detail="Only PDF and TXT files are supported",
        )

    content = await file.read(MAX_FILE_SIZE + 1)
    await file.close()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 5 MB limit",
        )

    content_hash = calculate_hash(content)

    existing = db.scalar(
        select(Document).where(
            Document.project_id == project_id,
            Document.content_hash == content_hash,
        )
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="This document is already uploaded to the project",
        )

    try:
        text = extract_text(filename, content)
        chunks = chunk_text(text)
    except DocumentProcessingError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    document = Document(
        project_id=project_id,
        filename=filename,
        content_hash=content_hash,
        text_length=len(text),
        chunk_count=len(chunks),
    )

    document.chunks = [
        DocumentChunk(**chunk)
        for chunk in chunks
    ]

    db.add(document)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Document already exists or could not be saved",
        )

    statement = (
        select(Document)
        .options(selectinload(Document.chunks))
        .where(Document.id == document.id)
    )

    return db.scalar(statement)


@router.get(
    "/",
    response_model=list[DocumentResponse],
)
def list_documents(
    project_id: int | None = None,
    db: Session = Depends(get_db),
):
    statement = select(Document)

    if project_id is not None:
        statement = statement.where(
            Document.project_id == project_id
        )

    statement = statement.order_by(
        Document.id.desc()
    )

    return db.scalars(statement).all()


@router.get(
    "/{document_id}",
    response_model=DocumentDetailResponse,
)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
):
    statement = (
        select(Document)
        .options(selectinload(Document.chunks))
        .where(Document.id == document_id)
    )

    document = db.scalar(statement)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return document


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    document_id_to_delete = document.id

    db.delete(document)
    db.commit()

    VectorService().delete_document
    (
        document_id_to_delete
    )
    return None
