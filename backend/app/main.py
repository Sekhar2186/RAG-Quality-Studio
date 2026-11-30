
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import Base, engine

from app.models.project import Project
from app.models.dataset import (
    EvaluationDataset,
    EvaluationExample,
)
from app.models.evaluation import (
    EvaluationRun,
    EvaluationResult,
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
from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)
from app.models.assessment_report import AssessmentReport

from app.models.external_connection import ExternalConnection

from app.models.external_execution import (
    ExternalExecution,
    ExternalExecutionResult,
)
from app.api.external_connections import (
    router as external_connections_router,
)
from app.api.external_executions import (
    router as external_executions_router,
)
from app.api.external_assessments import (
    router as external_assessments_router,
)

from app.api.projects import router as projects_router
from app.api.datasets import router as datasets_router
from app.api.evaluations import router as evaluations_router
from app.api.documents import router as documents_router
from app.api.retrieval import router as retrieval_router
from app.api.rag import router as rag_router
from app.api.live_evaluations import router as live_evaluations_router
from app.api.faithfulness import router as faithfulness_router
from app.api.relevance import router as relevance_router
from app.api.diagnosis import router as diagnosis_router
from app.api.optimization import router as optimization_router
from app.api.external_rag import router as external_rag_router
from app.api.reports import router as reports_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RAG Quality Studio API",
    description=(
        "Evaluate, diagnose, compare, and improve "
        "Retrieval-Augmented Generation systems."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(projects_router)
app.include_router(datasets_router)
app.include_router(evaluations_router)
app.include_router(documents_router)
app.include_router(retrieval_router)
app.include_router(rag_router)
app.include_router(live_evaluations_router)
app.include_router(faithfulness_router)
app.include_router(relevance_router)
app.include_router(diagnosis_router)
app.include_router(optimization_router)
app.include_router(external_rag_router)
app.include_router(reports_router)
app.include_router(external_connections_router)
app.include_router(external_executions_router)
app.include_router(external_assessments_router)


@app.get("/")
def root():
    return {
        "name": "RAG Quality Studio",
        "version": "1.0.0",
        "status": "running",
        "message": "Evaluate. Diagnose. Compare. Improve.",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "rag-quality-studio-backend",
    }
