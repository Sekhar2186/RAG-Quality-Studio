
import pytest

from fastapi.testclient import TestClient

from main import create_app
from retrieval import TfidfRetriever
from generation import (
    GenerationResult,
    GenerationError,
    ABSTENTION_MESSAGE,
    DEFAULT_MODEL,
)


class FakeGenerator:

    model = DEFAULT_MODEL

    def __init__(self, error=None):

        self.error = error
        self.calls = []

    def generate(self, question, contexts):

        self.calls.append((question, contexts))

        if self.error is not None:
            raise self.error

        if not contexts:

            return GenerationResult(
                answer=ABSTENTION_MESSAGE,
                citation_ids=(),
                status="abstained",
                model=self.model,
                generation_time_seconds=0.0,
                model_invoked=False,
            )

        return GenerationResult(
            answer="Mock grounded answer.",
            citation_ids=(contexts[0].id,),
            status="answered",
            model=self.model,
            generation_time_seconds=0.25,
            model_invoked=True,
        )


@pytest.fixture
def generator():

    return FakeGenerator()


@pytest.fixture
def client(generator):

    app = create_app(
        retriever=TfidfRetriever(),
        generator=generator,
    )

    with TestClient(app) as test_client:
        yield test_client


def test_root(client):

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == (
        "College Helpdesk RAG"
    )


def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["knowledge_base"]["loaded"] is True
    assert data["knowledge_base"]["document_count"] == 15
    assert data["retrieval"]["top_k"] == 3
    assert data["generation"]["model"] == DEFAULT_MODEL

    assert data["generation"]["connectivity"] == (
        "not_checked"
    )


def test_swagger_documentation(client):

    assert client.get("/docs").status_code == 200


def test_openapi_specification(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert "/ask" in response.json()["paths"]


def test_successful_ask(client):

    response = client.post(
        "/ask",
        json={
            "question": (
                "What is the minimum attendance requirement?"
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answer"] == "Mock grounded answer."
    assert data["status"] == "answered"
    assert data["model_invoked"] is True

    assert data["citation_ids"] == [
        "attendance_policy"
    ]

    assert data["retrieved_contexts"][0]["id"] == (
        "attendance_policy"
    )

    assert data["retrieved_count"] == len(
        data["retrieved_contexts"]
    )

    assert data["retrieved_count"] <= 3


def test_response_context_structure(client):

    response = client.post(
        "/ask",
        json={"question": "Library opening hours"},
    )

    assert response.status_code == 200

    for context in response.json()["retrieved_contexts"]:

        assert set(context) == {
            "id",
            "title",
            "category",
            "text",
            "score",
        }

        assert context["id"]
        assert context["text"]
        assert 0 <= context["score"] <= 1


def test_citations_reference_retrieved_contexts(client):

    response = client.post(
        "/ask",
        json={"question": "Graduation credits"},
    )

    assert response.status_code == 200

    data = response.json()

    context_ids = {
        context["id"]
        for context in data["retrieved_contexts"]
    }

    assert set(data["citation_ids"]).issubset(
        context_ids
    )


def test_latency_fields(client):

    response = client.post(
        "/ask",
        json={"question": "Minimum attendance"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["retrieval_time_seconds"] >= 0
    assert data["generation_time_seconds"] == 0.25
    assert data["total_time_seconds"] >= 0


def test_no_evidence_abstention(client):

    response = client.post(
        "/ask",
        json={
            "question": (
                "quantum entanglement astrophysics"
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "abstained"
    assert data["answer"] == ABSTENTION_MESSAGE
    assert data["citation_ids"] == []
    assert data["retrieved_contexts"] == []
    assert data["retrieved_count"] == 0
    assert data["model_invoked"] is False
    assert data["generation_time_seconds"] == 0.0


def test_question_forwarding(client, generator):

    question = "What are the library opening hours?"

    response = client.post(
        "/ask",
        json={"question": question},
    )

    assert response.status_code == 200
    assert len(generator.calls) == 1
    assert generator.calls[0][0] == question


def test_question_whitespace_normalization(
    client,
    generator,
):

    response = client.post(
        "/ask",
        json={"question": "  Minimum attendance  "},
    )

    assert response.status_code == 200

    assert generator.calls[0][0] == (
        "Minimum attendance"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"question": ""},
        {"question": "   "},
        {"question": None},
        {"question": 123},
        {"question": True},
        {"question": []},
        {"question": "a" * 10001},
        {"question": "Attendance", "top_k": 5},
        {
            "question": "Attendance",
            "reference_answer": "75%",
        },
        {
            "question": "Attendance",
            "relevant_context_ids": [
                "attendance_policy"
            ],
        },
    ],
)
def test_invalid_requests(
    client,
    generator,
    payload,
):

    response = client.post(
        "/ask",
        json=payload,
    )

    assert response.status_code == 422
    assert generator.calls == []


def test_malformed_json(client):

    response = client.post(
        "/ask",
        content="{invalid json",
        headers={
            "Content-Type": "application/json"
        },
    )

    assert response.status_code == 422


def test_unsupported_http_method(client):

    assert client.get("/ask").status_code == 405


@pytest.mark.parametrize(
    "error_code, expected_status",
    [
        ("ollama_connection_failed", 503),
        ("ollama_timeout", 504),
        ("ollama_network_error", 502),
        ("ollama_http_error", 502),
        ("invalid_model_output", 502),
        ("invalid_citations", 502),
        ("truncated_generation", 502),
    ],
)
def test_generation_error_mapping(
    error_code,
    expected_status,
):

    generator = FakeGenerator(
        error=GenerationError(
            error_code,
            "Controlled test failure",
        )
    )

    app = create_app(
        retriever=TfidfRetriever(),
        generator=generator,
    )

    with TestClient(app) as client:

        response = client.post(
            "/ask",
            json={"question": "Minimum attendance"},
        )

    assert response.status_code == expected_status

    assert response.json()["detail"]["code"] == (
        error_code
    )


@pytest.mark.parametrize(
    "top_k",
    [0, -1, 101, True, 1.5, "3", None],
)
def test_invalid_top_k_configuration(top_k):

    with pytest.raises(ValueError):
        create_app(top_k=top_k)


def test_custom_top_k_configuration():

    app = create_app(
        retriever=TfidfRetriever(),
        generator=FakeGenerator(),
        top_k=1,
    )

    with TestClient(app) as client:

        response = client.post(
            "/ask",
            json={"question": "Minimum attendance"},
        )

        assert response.status_code == 200

        data = response.json()

        assert data["top_k"] == 1
        assert data["retrieved_count"] == 1


def test_generation_metadata(client):

    response = client.post(
        "/ask",
        json={"question": "Minimum attendance"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["model"] == DEFAULT_MODEL
    assert data["generation_version"] == "2.0"

    assert data["retrieval_method"] == (
        "tfidf_cosine_similarity"
    )
