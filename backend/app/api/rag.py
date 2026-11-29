
import re
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.project import Project

from app.schemas.rag import (
    RAGQuestionRequest,
    RAGAnswerResponse,
)

from app.services.rag_service import (
    RAGGenerationError,
    build_prompt,
    generate_with_ollama,
)

from app.services.vector_service import VectorService


router = APIRouter(
    prefix="/api/rag",
    tags=["RAG Generation"],
)


@router.post(
    "/ask",
    response_model=RAGAnswerResponse,
)
def ask_rag(
    payload: RAGQuestionRequest,
    db: Session = Depends(get_db),
):
    project = db.get(
        Project,
        payload.project_id,
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    vector_service = VectorService()

    try:
        retrieved_chunks = vector_service.search(
            project_id=payload.project_id,
            question=payload.question,
            top_k=payload.top_k,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    if not retrieved_chunks:
        raise HTTPException(
            status_code=400,
            detail=(
                "No indexed chunks found for this project. "
                "Upload and index documents first."
            ),
        )

    prompt = build_prompt(
        payload.question,
        retrieved_chunks,
    )

    start_time = time.perf_counter()

    try:
        generated = generate_with_ollama(prompt)
    except RAGGenerationError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )

    elapsed = time.perf_counter() - start_time

    valid_source_ids = {
        chunk["vector_id"]
        for chunk in retrieved_chunks
    }

    mentioned_ids = re.findall(
        r"\[(chunk_\d+)\]",
        generated["answer"],
    )

    citation_ids = list(
        dict.fromkeys(
            source_id
            for source_id in mentioned_ids
            if source_id in valid_source_ids
        )
    )

    return RAGAnswerResponse(
        project_id=payload.project_id,
        question=payload.question,
        answer=generated["answer"],
        model=generated["model"],
        retrieved_count=len(retrieved_chunks),
        retrieved_chunks=retrieved_chunks,
        citation_ids=citation_ids,
        generation_time_seconds=round(elapsed, 3),
    )
