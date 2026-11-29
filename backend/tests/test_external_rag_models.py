
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models.project import Project
from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)


def create_test_engine():
    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(
        bind=engine,
        tables=[
            Project.__table__,
            ExternalRAGRun.__table__,
            ExternalRAGTraceRecord.__table__,
        ],
    )

    return engine


def test_external_rag_tables_created():
    engine = create_test_engine()

    try:
        tables = inspect(engine).get_table_names()

        assert "external_rag_runs" in tables
        assert "external_rag_traces" in tables
    finally:
        engine.dispose()


def test_external_rag_run_storage():
    engine = create_test_engine()

    try:
        with Session(engine) as db:
            run = ExternalRAGRun(
                project_id=1,
                source_name="College Chatbot",
                source_type="json",
                trace_count=1,
                source_metadata={"version": "v1"},
            )

            db.add(run)
            db.commit()

            saved = db.scalar(
                select(ExternalRAGRun)
            )

            assert saved.source_name == "College Chatbot"
            assert saved.source_type == "json"
            assert saved.trace_count == 1
            assert saved.source_metadata["version"] == "v1"
            assert saved.created_at is not None
    finally:
        engine.dispose()


def test_external_trace_preserves_missing_evidence():
    engine = create_test_engine()

    try:
        with Session(engine) as db:
            run = ExternalRAGRun(
                project_id=1,
                source_name="Minimal RAG",
                source_type="json",
                trace_count=1,
            )

            run.traces.append(
                ExternalRAGTraceRecord(
                    question="What is RAG?",
                    generated_answer="Retrieval-Augmented Generation",
                    reference_answer=None,
                    retrieved_contexts=None,
                    citation_ids=None,
                    relevant_context_ids=None,
                    generation_time_seconds=None,
                )
            )

            db.add(run)
            db.commit()

            trace = db.scalar(
                select(ExternalRAGTraceRecord)
            )

            assert trace.reference_answer is None
            assert trace.retrieved_contexts is None
            assert trace.citation_ids is None
            assert trace.relevant_context_ids is None
            assert trace.generation_time_seconds is None
    finally:
        engine.dispose()


def test_empty_contexts_preserved():
    engine = create_test_engine()

    try:
        with Session(engine) as db:
            run = ExternalRAGRun(
                project_id=1,
                source_name="Empty Retrieval",
                source_type="csv",
                trace_count=1,
            )

            run.traces.append(
                ExternalRAGTraceRecord(
                    question="Question",
                    generated_answer="Answer",
                    retrieved_contexts=[],
                    citation_ids=[],
                    relevant_context_ids=[],
                )
            )

            db.add(run)
            db.commit()

            trace = db.scalar(
                select(ExternalRAGTraceRecord)
            )

            assert trace.retrieved_contexts == []
            assert trace.citation_ids == []
            assert trace.relevant_context_ids == []
    finally:
        engine.dispose()


def test_deleting_run_deletes_traces():
    engine = create_test_engine()

    try:
        with Session(engine) as db:
            run = ExternalRAGRun(
                project_id=1,
                source_name="Test RAG",
                source_type="json",
                trace_count=1,
            )

            run.traces.append(
                ExternalRAGTraceRecord(
                    question="Question",
                    generated_answer="Answer",
                )
            )

            db.add(run)
            db.commit()

            db.delete(run)
            db.commit()

            remaining = db.scalars(
                select(ExternalRAGTraceRecord)
            ).all()

            assert remaining == []
    finally:
        engine.dispose()
