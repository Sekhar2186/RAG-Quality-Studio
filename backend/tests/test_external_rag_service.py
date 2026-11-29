
import json

import pytest

from app.services.external_rag_service import (
    parse_external_rag_file,
)


def test_import_complete_json():
    payload = {
        "source_name": "College Chatbot",
        "traces": [
            {
                "question": "What is the deadline?",
                "generated_answer": "June 30",
                "reference_answer": "June 30",
                "retrieved_contexts": [
                    {
                        "id": "doc-1",
                        "text": "Deadline is June 30",
                    }
                ],
                "citation_ids": ["doc-1"],
                "generation_time_seconds": 1.2,
            }
        ],
    }

    result = parse_external_rag_file(
        "results.json",
        json.dumps(payload).encode(),
    )

    assert result.source_name == "College Chatbot"
    assert len(result.traces) == 1
    assert result.traces[0].retrieved_contexts[0].id == "doc-1"


def test_import_minimal_json():
    payload = {
        "source_name": "Minimal RAG",
        "traces": [
            {
                "question": "What is RAG?",
                "generated_answer": "Retrieval-Augmented Generation",
            }
        ],
    }

    result = parse_external_rag_file(
        "results.json",
        json.dumps(payload).encode(),
    )

    assert result.traces[0].reference_answer is None
    assert result.traces[0].retrieved_contexts is None


def test_import_csv():
    content = (
        "question,generated_answer,reference_answer,"
        "retrieved_contexts,citation_ids\n"
        'What is RAG?,Retrieval AI,Retrieval AI,'
        '"[{""id"":""doc-1"",""text"":""Evidence""}]",'
        '"[""doc-1""]"\n'
    ).encode()

    result = parse_external_rag_file(
        "external_results.csv",
        content,
    )

    assert result.source_name == "external_results"
    assert len(result.traces) == 1
    assert result.traces[0].citation_ids == ["doc-1"]


def test_csv_missing_reference_remains_none():
    content = (
        "question,generated_answer\n"
        "What is RAG?,Retrieval AI\n"
    ).encode()

    result = parse_external_rag_file(
        "results.csv",
        content,
    )

    assert result.traces[0].reference_answer is None
    assert result.traces[0].retrieved_contexts is None


def test_empty_json_traces_rejected():
    payload = {
        "source_name": "Empty",
        "traces": [],
    }

    with pytest.raises(ValueError):
        parse_external_rag_file(
            "results.json",
            json.dumps(payload).encode(),
        )


def test_invalid_json_rejected():
    with pytest.raises(ValueError):
        parse_external_rag_file(
            "results.json",
            b"{invalid",
        )


def test_invalid_csv_json_field_rejected():
    content = (
        "question,generated_answer,citation_ids\n"
        "Question,Answer,not-json\n"
    ).encode()

    with pytest.raises(ValueError):
        parse_external_rag_file(
            "results.csv",
            content,
        )


def test_unsupported_extension_rejected():
    with pytest.raises(ValueError):
        parse_external_rag_file(
            "results.txt",
            b"test",
        )


def test_upload_size_limit():
    with pytest.raises(
        ValueError,
        match="5 MB",
    ):
        parse_external_rag_file(
            "results.json",
            b"x" * (5 * 1024 * 1024 + 1),
        )


def test_invalid_trace_rejected():
    payload = {
        "source_name": "Invalid",
        "traces": [
            {
                "question": " ",
                "generated_answer": "Answer",
            }
        ],
    }

    with pytest.raises(ValueError):
        parse_external_rag_file(
            "results.json",
            json.dumps(payload).encode(),
        )


def test_csv_duplicate_headers_rejected():
    content = (
        "question,question,generated_answer\n"
        "First,Second,Answer\n"
    ).encode()

    with pytest.raises(
        ValueError,
        match="duplicate column",
    ):
        parse_external_rag_file(
            "results.csv",
            content,
        )


def test_json_trace_limit():
    payload = {
        "source_name": "Too Many",
        "traces": [
            {
                "question": "Question",
                "generated_answer": "Answer",
            }
            for _ in range(1001)
        ],
    }

    with pytest.raises(
        ValueError,
        match="1000",
    ):
        parse_external_rag_file(
            "results.json",
            json.dumps(payload).encode(),
        )
