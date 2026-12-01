
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from retrieval import TfidfRetriever
from generation import (
    OllamaGenerator,
    GenerationError,
    GENERATION_VERSION,
)


APP_NAME = "College Helpdesk RAG"
APP_VERSION = "1.0.0"
DEFAULT_TOP_K = 3


class AskRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
    )

    question: str = Field(
        min_length=1,
        max_length=10000,
    )


class RetrievedContextResponse(BaseModel):

    id: str
    title: str
    category: str
    text: str
    score: float = Field(ge=0, le=1)


class AskResponse(BaseModel):

    question: str
    answer: str
    retrieved_contexts: list[RetrievedContextResponse]
    citation_ids: list[str]

    status: Literal["answered", "abstained"]

    model: str
    model_invoked: bool

    retrieval_time_seconds: float = Field(ge=0)
    generation_time_seconds: float = Field(ge=0)
    total_time_seconds: float = Field(ge=0)

    top_k: int
    retrieved_count: int

    retrieval_method: str
    generation_version: str


def create_app(
    retriever=None,
    generator=None,
    top_k: int = DEFAULT_TOP_K,
) -> FastAPI:

    if type(top_k) is not int or not 1 <= top_k <= 100:
        raise ValueError("top_k must be an integer from 1 to 100")

    @asynccontextmanager
    async def lifespan(app: FastAPI):

        app.state.retriever = (
            retriever
            if retriever is not None
            else TfidfRetriever()
        )

        app.state.generator = (
            generator
            if generator is not None
            else OllamaGenerator()
        )

        app.state.top_k = top_k

        yield

    app = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Independent local RAG application "
            "for evaluating college policy questions. "
            "Uses a synthetic college knowledge base."
        ),
        lifespan=lifespan,
    )

    @app.get("/")
    def root():

        return {
            "application": APP_NAME,
            "version": APP_VERSION,
            "description": (
                "Independent RAG evaluation target"
            ),
            "documentation": "/docs",
            "health": "/health",
            "ask_endpoint": "/ask",
        }

    @app.get("/health")
    def health(request: Request):

        return {
            "status": "ok",
            "application": APP_NAME,
            "version": APP_VERSION,
            "knowledge_base": {
                "loaded": True,
                "document_count": (
                    request.app.state.retriever.document_count
                ),
            },
            "retrieval": {
                "method": "tfidf_cosine_similarity",
                "top_k": request.app.state.top_k,
            },
            "generation": {
                "model": request.app.state.generator.model,
                "version": GENERATION_VERSION,
                "provider": "ollama",
                "connectivity": "not_checked",
            },
        }

    @app.post(
        "/ask",
        response_model=AskResponse,
    )
    def ask(
        payload: AskRequest,
        request: Request,
    ):

        total_start = perf_counter()

        retriever = request.app.state.retriever
        generator = request.app.state.generator
        top_k = request.app.state.top_k

        retrieval_start = perf_counter()

        try:

            contexts = retriever.retrieve(
                payload.question,
                top_k=top_k,
            )

        except ValueError as error:

            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_retrieval_request",
                    "message": str(error),
                },
            ) from error

        retrieval_time = (
            perf_counter() - retrieval_start
        )

        try:

            result = generator.generate(
                payload.question,
                contexts,
            )

        except GenerationError as error:

            status_code = {
                "ollama_connection_failed": 503,
                "ollama_timeout": 504,
                "ollama_network_error": 502,
                "ollama_http_error": 502,
            }.get(error.code, 502)

            raise HTTPException(
                status_code=status_code,
                detail={
                    "code": error.code,
                    "message": str(error),
                },
            ) from error

        serialized_contexts = [
            RetrievedContextResponse(
                id=context.id,
                title=context.title,
                category=context.category,
                text=context.text,
                score=context.score,
            )
            for context in contexts
        ]

        total_time = perf_counter() - total_start

        return AskResponse(
            question=payload.question,
            answer=result.answer,
            retrieved_contexts=serialized_contexts,
            citation_ids=list(result.citation_ids),
            status=result.status,
            model=result.model,
            model_invoked=result.model_invoked,
            retrieval_time_seconds=retrieval_time,
            generation_time_seconds=(
                result.generation_time_seconds
            ),
            total_time_seconds=total_time,
            top_k=top_k,
            retrieved_count=len(contexts),
            retrieval_method="tfidf_cosine_similarity",
            generation_version=GENERATION_VERSION,
        )

    return app


app = create_app()
