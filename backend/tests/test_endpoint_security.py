import pytest

from app.services.endpoint_security_service import (
    EndpointSecurityError,
    validate_endpoint_url,
)


@pytest.fixture(autouse=True)
def reset_allowlist(monkeypatch):

    monkeypatch.delenv(
        "RAG_ALLOWED_ENDPOINTS",
        raising=False,
    )


def test_default_endpoint_allowed():

    endpoint = "http://127.0.0.1:9000/ask"

    assert validate_endpoint_url(endpoint) == endpoint


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "https://example.com/ask",
        "http://localhost:9000/ask",
        "http://192.168.1.10:9000/ask",
        "http://10.0.0.1:9000/ask",
        "http://169.254.169.254/latest",
        "file:///etc/passwd",
        "ftp://127.0.0.1:9000/ask",
        "http://127.0.0.1:9001/ask",
        "http://127.0.0.1:9000/admin",
        "http://127.0.0.1:9000/ask?token=secret",
        "http://127.0.0.1:9000/ask#fragment",
        "http://user:pass@127.0.0.1:9000/ask",
        "http://127.0.0.1:9000/../ask",
        "http://127.0.0.1:9000/%61sk",
        "http://127.0.0.1:9000/ask\n",
        "http://127.0.0.1/ask",
        "http://127.0.0.1:99999/ask",
        "http://2130706433:9000/ask",
        "http://127.1:9000/ask",
        "http://127.0.0.1:09000/ask",
        "http://127.0.0.1:9000\\ask",
    ],
)
def test_unsafe_endpoints_rejected(endpoint):

    with pytest.raises(EndpointSecurityError):

        validate_endpoint_url(endpoint)


def test_custom_allowlisted_endpoint(monkeypatch):

    endpoint = "http://127.0.0.1:9001/query"

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        endpoint,
    )

    assert validate_endpoint_url(endpoint) == endpoint


def test_allowlisted_remote_address_still_rejected(
    monkeypatch,
):

    endpoint = "https://example.com/ask"

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        endpoint,
    )

    with pytest.raises(EndpointSecurityError):

        validate_endpoint_url(endpoint)


def test_ipv6_loopback_allowed(monkeypatch):

    endpoint = "http://[::1]:9000/ask"

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        endpoint,
    )

    assert validate_endpoint_url(endpoint) == endpoint


def test_empty_allowlist_blocks_default(monkeypatch):

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        "",
    )

    with pytest.raises(EndpointSecurityError):

        validate_endpoint_url(
            "http://127.0.0.1:9000/ask"
        )