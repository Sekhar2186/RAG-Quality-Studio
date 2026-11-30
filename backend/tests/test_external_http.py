import json

import httpx
import pytest

from app.schemas.external_connection import (
    ExternalConnectionCreate,
)

from app.services.external_http_service import (
    MAX_RESPONSE_BYTES,
    execute_external_question,
)


@pytest.fixture(autouse=True)
def reset_allowlist(monkeypatch):

    monkeypatch.delenv(
        "RAG_ALLOWED_ENDPOINTS",
        raising=False,
    )


def make_connection(**overrides):

    data = {
        "project_id": 1,
        "name": "Test RAG",
        "endpoint_url": (
            "http://127.0.0.1:9000/ask"
        ),
    }

    data.update(overrides)

    return ExternalConnectionCreate(**data)


def execute(handler, connection=None, **kwargs):

    return execute_external_question(
        connection=connection or make_connection(),
        question="What is attendance?",
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


def test_successful_request():

    def handler(request):

        assert request.method == "POST"

        assert json.loads(request.content) == {
            "question": "What is attendance?"
        }

        return httpx.Response(
            200,
            json={
                "answer": "75%",
                "retrieved_contexts": [
                    {
                        "id": "doc-1",
                        "text": "Attendance is 75%",
                    }
                ],
                "citation_ids": ["doc-1"],
            },
        )

    result = execute(
        handler,
        reference_answer="75%",
        relevant_context_ids=["doc-1"],
    )

    assert result.success is True
    assert result.http_status_code == 200
    assert result.trace.generated_answer == "75%"
    assert result.trace.reference_answer == "75%"
    assert result.request_duration_seconds >= 0
    assert result.error_code is None


def test_reference_answer_not_sent():

    def handler(request):

        payload = json.loads(request.content)

        assert payload == {
            "question": "What is attendance?"
        }

        assert "reference_answer" not in payload
        assert "relevant_context_ids" not in payload

        return httpx.Response(
            200,
            json={"answer": "90%"},
        )

    result = execute(
        handler,
        reference_answer="75%",
        relevant_context_ids=["doc-1"],
    )

    assert result.success
    assert result.trace.generated_answer == "90%"
    assert result.trace.reference_answer == "75%"


def test_blocked_endpoint_never_called():

    def handler(request):

        raise AssertionError(
            "Blocked endpoint must not be contacted"
        )

    result = execute(
        handler,
        connection=make_connection(
            endpoint_url="https://example.com/ask"
        ),
    )

    assert result.success is False
    assert result.error_code == "endpoint_blocked"
    assert result.request_duration_seconds is None


def test_redirect_not_followed():

    calls = []

    def handler(request):

        calls.append(str(request.url))

        return httpx.Response(
            302,
            headers={
                "Location": "https://example.com/ask"
            },
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "redirect_blocked"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 429, 500, 503],
)
def test_http_errors(status_code):

    def handler(request):

        return httpx.Response(
            status_code,
            json={"error": "External failure"},
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "http_error"
    assert result.http_status_code == status_code
    assert result.trace is None


def test_connection_error():

    def handler(request):

        raise httpx.ConnectError(
            "Connection refused",
            request=request,
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "connection_failed"


def test_timeout_error():

    def handler(request):

        raise httpx.ReadTimeout(
            "Timed out",
            request=request,
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "request_timeout"


def test_network_error():

    def handler(request):

        raise httpx.ReadError(
            "Network failure",
            request=request,
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "network_error"


def test_invalid_json():

    def handler(request):

        return httpx.Response(
            200,
            content=b"{invalid",
            headers={
                "Content-Type": "application/json"
            },
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "invalid_json"


def test_non_finite_json_rejected():

    def handler(request):

        return httpx.Response(
            200,
            content=b'{"answer":"75%","value":NaN}',
            headers={
                "Content-Type": "application/json"
            },
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "invalid_json"


def test_invalid_content_type():

    def handler(request):

        return httpx.Response(
            200,
            text="<html>Invalid response</html>",
            headers={
                "Content-Type": "text/html"
            },
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "invalid_content_type"


def test_response_size_limit():

    def handler(request):

        return httpx.Response(
            200,
            content=b"x" * (
                MAX_RESPONSE_BYTES + 1
            ),
            headers={
                "Content-Type": "application/json"
            },
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "response_too_large"


def test_missing_answer_mapping():

    def handler(request):

        return httpx.Response(
            200,
            json={"response": "75%"},
        )

    result = execute(handler)

    assert result.success is False
    assert result.error_code == "response_mapping_error"


def test_minimal_response_preserved():

    def handler(request):

        return httpx.Response(
            200,
            json={"answer": "75%"},
        )

    result = execute(handler)

    assert result.success is True
    assert result.trace.retrieved_contexts is None
    assert result.trace.citation_ids is None
    assert result.trace.generation_time_seconds is None


def test_request_duration_recorded():

    def handler(request):

        return httpx.Response(
            200,
            json={"answer": "75%"},
        )

    result = execute(handler)

    assert result.success is True

    assert result.request_duration_seconds >= 0

    assert result.trace.metadata[
        "request_duration_seconds"
    ] == result.request_duration_seconds


def test_no_automatic_retry():

    calls = []

    def handler(request):

        calls.append(request)

        return httpx.Response(
            503,
            json={"error": "Unavailable"},
        )

    result = execute(handler)

    assert result.success is False
    assert len(calls) == 1