import pytest

from app.schemas.external_connection import (
    RequestMapping,
    ResponseMapping,
)

from app.services.external_adapter_service import (
    ExternalAdapterError,
    build_external_request,
    normalize_external_response,
)


def normalize(payload, mapping=None, **kwargs):

    return normalize_external_response(
        question="What is attendance?",
        payload=payload,
        mapping=mapping or ResponseMapping(),
        **kwargs,
    )


def test_default_request():

    result = build_external_request(
        "What is RAG?",
        RequestMapping(),
    )

    assert result == {
        "question": "What is RAG?"
    }


def test_custom_question_field():

    result = build_external_request(
        "What is RAG?",
        RequestMapping(
            question_field="query"
        ),
    )

    assert result == {
        "query": "What is RAG?"
    }


@pytest.mark.parametrize(
    "question",
    ["", " ", "\n", "x" * 10001],
)
def test_invalid_question_rejected(question):

    with pytest.raises(ExternalAdapterError):

        build_external_request(
            question,
            RequestMapping(),
        )


def test_complete_response():

    trace = normalize(
        {
            "answer": "75%",
            "retrieved_contexts": [
                {
                    "id": "doc-1",
                    "text": "Attendance is 75%",
                    "score": 0.95,
                }
            ],
            "citation_ids": ["doc-1"],
        },
        reference_answer="75%",
        relevant_context_ids=["doc-1"],
    )

    assert trace.generated_answer == "75%"
    assert trace.reference_answer == "75%"
    assert trace.retrieved_contexts[0].id == "doc-1"
    assert trace.retrieved_contexts[0].score == 0.95
    assert trace.citation_ids == ["doc-1"]
    assert trace.relevant_context_ids == ["doc-1"]


def test_nested_response_mapping():

    trace = normalize(
        {
            "data": {
                "response": "75%",
                "documents": [
                    {
                        "document_id": "doc-1",
                        "content": "Attendance is 75%",
                    }
                ],
                "sources": ["doc-1"],
            }
        },
        ResponseMapping(
            answer_path="data.response",
            contexts_path="data.documents",
            citations_path="data.sources",
            context_id_field="document_id",
            context_text_field="content",
        ),
    )

    assert trace.generated_answer == "75%"
    assert trace.retrieved_contexts[0].id == "doc-1"
    assert trace.citation_ids == ["doc-1"]


def test_missing_evidence_preserved():

    trace = normalize({
        "answer": "75%"
    })

    assert trace.retrieved_contexts is None
    assert trace.citation_ids is None
    assert trace.reference_answer is None
    assert trace.relevant_context_ids is None
    assert trace.generation_time_seconds is None


def test_empty_evidence_preserved():

    trace = normalize({
        "answer": "75%",
        "retrieved_contexts": [],
        "citation_ids": [],
    })

    assert trace.retrieved_contexts == []
    assert trace.citation_ids == []


def test_null_evidence_preserved():

    trace = normalize({
        "answer": "75%",
        "retrieved_contexts": None,
        "citation_ids": None,
    })

    assert trace.retrieved_contexts is None
    assert trace.citation_ids is None


def test_empty_answer_preserved():

    trace = normalize({
        "answer": ""
    })

    assert trace.generated_answer == ""


def test_independent_ground_truth():

    trace = normalize(
        {
            "answer": "90%",
            "reference_answer": "90%",
            "relevant_context_ids": ["wrong-doc"],
        },
        reference_answer="75%",
        relevant_context_ids=["correct-doc"],
    )

    assert trace.generated_answer == "90%"
    assert trace.reference_answer == "75%"

    assert trace.relevant_context_ids == [
        "correct-doc"
    ]


def test_latency_fields_remain_separate():

    trace = normalize(
        {
            "answer": "75%",
            "timing": {
                "generation": 1.2
            },
        },
        ResponseMapping(
            generation_time_path="timing.generation"
        ),
        request_duration_seconds=1.8,
    )

    assert trace.generation_time_seconds == 1.2

    assert trace.metadata[
        "request_duration_seconds"
    ] == 1.8


def test_request_duration_not_used_as_generation_time():

    trace = normalize(
        {"answer": "75%"},
        request_duration_seconds=1.8,
    )

    assert trace.generation_time_seconds is None

    assert trace.metadata[
        "request_duration_seconds"
    ] == 1.8


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [],
        {"answer": None},
        {"answer": 75},
        {"answer": ["75%"]},
        {
            "answer": "75%",
            "retrieved_contexts": "invalid",
        },
        {
            "answer": "75%",
            "retrieved_contexts": [123],
        },
        {
            "answer": "75%",
            "retrieved_contexts": [
                {"text": "Evidence"}
            ],
        },
        {
            "answer": "75%",
            "retrieved_contexts": [
                {"id": "doc-1"}
            ],
        },
        {
            "answer": "75%",
            "retrieved_contexts": [
                {"id": "doc-1", "text": " "}
            ],
        },
        {
            "answer": "75%",
            "retrieved_contexts": [
                {"id": "doc-1", "text": "A"},
                {"id": "doc-1", "text": "B"},
            ],
        },
        {
            "answer": "75%",
            "citation_ids": "doc-1",
        },
        {
            "answer": "75%",
            "citation_ids": [123],
        },
        {
            "answer": "75%",
            "citation_ids": [" "],
        },
        {
            "answer": "75%",
            "retrieved_contexts": [
                {
                    "id": "doc-1",
                    "text": "Evidence",
                    "score": True,
                }
            ],
        },
    ],
)
def test_invalid_response_rejected(payload):

    with pytest.raises(ExternalAdapterError):

        normalize(payload)


@pytest.mark.parametrize(
    "value",
    [
        -1,
        True,
        "1.2",
        float("inf"),
        float("nan"),
    ],
)
def test_invalid_generation_time(value):

    with pytest.raises(ExternalAdapterError):

        normalize(
            {
                "answer": "75%",
                "generation": value,
            },
            ResponseMapping(
                generation_time_path="generation"
            ),
        )


def test_invalid_nested_path():

    with pytest.raises(ExternalAdapterError):

        normalize(
            {
                "data": "invalid"
            },
            ResponseMapping(
                answer_path="data.answer"
            ),
        )


def test_disabled_optional_mappings():

    trace = normalize(
        {
            "answer": "75%",
            "retrieved_contexts": [],
            "citation_ids": [],
        },
        ResponseMapping(
            contexts_path=None,
            citations_path=None,
        ),
    )

    assert trace.retrieved_contexts is None
    assert trace.citation_ids is None