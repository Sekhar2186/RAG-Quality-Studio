
import pytest
from pydantic import ValidationError

from app.schemas.external_rag import (
    ExternalRAGTrace,
    ExternalRAGTraceImport,
)


def test_minimal_external_trace():
    trace = ExternalRAGTrace(
        question="What is RAG?",
        generated_answer="Retrieval-Augmented Generation",
    )

    assert trace.reference_answer is None
    assert trace.retrieved_contexts is None
    assert trace.citation_ids is None
    assert trace.generation_time_seconds is None


def test_complete_external_trace():
    trace = ExternalRAGTrace(
        question="What is the deadline?",
        generated_answer="June 30",
        reference_answer="June 30",
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "The deadline is June 30",
                "score": 0.95,
            }
        ],
        citation_ids=["doc-1"],
        relevant_context_ids=["doc-1"],
        generation_time_seconds=1.25,
    )

    assert len(trace.retrieved_contexts) == 1
    assert trace.retrieved_contexts[0].score == 0.95


def test_missing_contexts_different_from_empty_contexts():
    missing = ExternalRAGTrace(
        question="Question",
        generated_answer="Answer",
    )

    empty = ExternalRAGTrace(
        question="Question",
        generated_answer="Answer",
        retrieved_contexts=[],
    )

    assert missing.retrieved_contexts is None
    assert empty.retrieved_contexts == []


def test_duplicate_context_ids_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTrace(
            question="Question",
            generated_answer="Answer",
            retrieved_contexts=[
                {"id": "doc-1", "text": "First"},
                {"id": "doc-1", "text": "Second"},
            ],
        )


def test_blank_question_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTrace(
            question="   ",
            generated_answer="Answer",
        )


def test_negative_generation_time_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTrace(
            question="Question",
            generated_answer="Answer",
            generation_time_seconds=-1,
        )


def test_external_trace_import():
    payload = ExternalRAGTraceImport(
        source_name="External Chatbot",
        traces=[
            {
                "question": "What is RAG?",
                "generated_answer": "A retrieval-based AI technique",
            }
        ],
    )

    assert payload.source_name == "External Chatbot"
    assert len(payload.traces) == 1


def test_empty_trace_import_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTraceImport(
            source_name="External Chatbot",
            traces=[],
        )


def test_blank_source_name_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTraceImport(
            source_name="   ",
            traces=[
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                }
            ],
        )


def test_unknown_trace_fields_rejected():
    with pytest.raises(ValidationError):
        ExternalRAGTrace(
            question="Question",
            generated_answer="Answer",
            unsupported_field="value",
        )
