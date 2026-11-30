import os
from urllib.parse import urlsplit


DEFAULT_ALLOWED_ENDPOINTS = frozenset({
    "http://127.0.0.1:9000/ask",
})


class EndpointSecurityError(ValueError):
    pass


def get_allowed_endpoints() -> frozenset[str]:

    configured = os.getenv(
        "RAG_ALLOWED_ENDPOINTS"
    )

    if configured is None:
        return DEFAULT_ALLOWED_ENDPOINTS

    return frozenset(
        endpoint.strip()
        for endpoint in configured.split(",")
        if endpoint.strip()
    )


def validate_endpoint_url(
    endpoint_url: str,
) -> str:

    if not isinstance(endpoint_url, str):
        raise EndpointSecurityError(
            "Endpoint must be a string"
        )

    if not endpoint_url:
        raise EndpointSecurityError(
            "Endpoint cannot be empty"
        )

    if len(endpoint_url) > 2048:
        raise EndpointSecurityError(
            "Endpoint URL is too long"
        )

    if any(
        character.isspace()
        or ord(character) < 32
        or ord(character) == 127
        for character in endpoint_url
    ):
        raise EndpointSecurityError(
            "Endpoint contains invalid characters"
        )

    if any(
        character in endpoint_url
        for character in ("\\", "%", "?", "#")
    ):
        raise EndpointSecurityError(
            "Encoded URLs, queries and fragments "
            "are not supported"
        )

    try:

        parsed = urlsplit(endpoint_url)

        hostname = parsed.hostname

        port = parsed.port

    except ValueError as error:

        raise EndpointSecurityError(
            "Invalid endpoint URL"
        ) from error

    if parsed.scheme not in ("http", "https"):

        raise EndpointSecurityError(
            "Only HTTP and HTTPS are supported"
        )

    if (
        parsed.username is not None
        or parsed.password is not None
    ):

        raise EndpointSecurityError(
            "URL credentials are not permitted"
        )

    if hostname not in (
        "127.0.0.1",
        "::1",
    ):

        raise EndpointSecurityError(
            "Only literal loopback addresses "
            "are currently supported"
        )

    if port is None or port < 1:

        raise EndpointSecurityError(
            "An explicit valid port is required"
        )

    if not parsed.path.startswith("/"):

        raise EndpointSecurityError(
            "An endpoint path is required"
        )

    if any(
        segment in (".", "..")
        for segment in parsed.path.split("/")
    ):

        raise EndpointSecurityError(
            "Relative path segments are not permitted"
        )

    expected_host = (
        "[::1]"
        if hostname == "::1"
        else hostname
    )

    expected_url = (
        f"{parsed.scheme}://"
        f"{expected_host}:{port}"
        f"{parsed.path}"
    )

    if endpoint_url != expected_url:

        raise EndpointSecurityError(
            "Endpoint URL must use canonical formatting"
        )

    if endpoint_url not in get_allowed_endpoints():

        raise EndpointSecurityError(
            "Endpoint is not explicitly allowlisted"
        )

    return endpoint_url