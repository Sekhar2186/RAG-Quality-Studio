
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.project import Project
from app.models.document import Document, DocumentChunk

from app.schemas.retrieval import (
    SearchRequest,
    SearchResponse,
    IndexResponse,
)

from app.services.vector_service import VectorService


router = APIRouter(
    prefix="/api/retrieval",
    tags=["Semantic Retrieval"],
)


@router.post(
    "/index/{project_id}",
    response_model=IndexResponse,
)
def index_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    documents = db.scalars(
        select(Document).where(
            Document.project_id == project_id
        )
    ).all()

    document_ids = [
        document.id
        for document in documents
    ]

    if not document_ids:
        raise HTTPException(
            status_code=400,
            detail="Upload documents before indexing.",
        )

    chunks = db.scalars(
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id.in_(
                document_ids
            )
        )
        .order_by(DocumentChunk.id)
    ).all()

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="No document chunks available.",
        )

    service = VectorService()

    indexed_count = service.index_chunks(
        project_id=project_id,
        chunks=chunks,
    )

    return IndexResponse(
        project_id=project_id,
        documents_found=len(documents),
        chunks_indexed=indexed_count,
        message="Document embeddings indexed successfully.",
    )


@router.post(
    "/search",
    response_model=SearchResponse,
)
def semantic_search(
    request: SearchRequest,
    db: Session = Depends(get_db),
):
    project = db.get(
        Project,
        request.project_id,
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    service = VectorService()

    results = service.search(
        project_id=request.project_id,
        question=request.question,
        top_k=request.top_k,
    )

    return SearchResponse(
        project_id=request.project_id,
        question=request.question,
        top_k=request.top_k,
        retrieved_count=len(results),
        results=results,
    )
