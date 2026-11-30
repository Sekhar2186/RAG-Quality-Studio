import json
from dataclasses import dataclass
from time import perf_counter

import httpx

from app.schemas.external_connection import (
    ExternalConnectionCreate,
)

from app.schemas.external_rag import (
    ExternalRAGTrace,
)

from app.services.endpoint_security_service import (
    EndpointSecurityError,
    validate_endpoint_url,
)

from app.services.external_adapter_service import (
    ExternalAdapterError,
    build_external_request,
    normalize_external_response,
)


MAX_RESPONSE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class ExternalHTTPResult:

    success: bool

    http_status_code: int | None = None

    request_duration_seconds: float | None = None

    trace: ExternalRAGTrace | None = None

    error_code: str | None = None

    error_message: str | None = None


def reject_json_constant(value: str):

    raise ValueError(
        "Non-finite JSON values are not supported"
    )


def execute_external_question(
    *,
    connection: ExternalConnectionCreate,
    question: str,
    reference_answer: str | None = None,
    relevant_context_ids: list[str] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> ExternalHTTPResult:

    try:

        endpoint = validate_endpoint_url(
            connection.endpoint_url
        )

    except EndpointSecurityError:

        return ExternalHTTPResult(
            success=False,
            error_code="endpoint_blocked",
            error_message=(
                "Endpoint failed security validation"
            ),
        )

    try:

        request_payload = build_external_request(
            question,
            connection.request_mapping,
        )

    except ExternalAdapterError as error:

        return ExternalHTTPResult(
            success=False,
            error_code="invalid_request",
            error_message=str(error),
        )

    status_code = None
    duration = None
    started = perf_counter()

    def failure(
        code: str,
        message: str,
    ) -> ExternalHTTPResult:

        return ExternalHTTPResult(
            success=False,
            http_status_code=status_code,
            request_duration_seconds=(
                duration
                if duration is not None
                else perf_counter() - started
            ),
            error_code=code,
            error_message=message,
        )

    try:

        with httpx.Client(
            timeout=httpx.Timeout(
                float(connection.timeout_seconds)
            ),
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        ) as client:

            with client.stream(
                "POST",
                endpoint,
                json=request_payload,
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                },
            ) as response:

                status_code = response.status_code

                if 300 <= status_code < 400:

                    return failure(
                        "redirect_blocked",
                        "External redirects are not allowed",
                    )

                if not 200 <= status_code < 300:

                    return failure(
                        "http_error",
                        f"External API returned HTTP {status_code}",
                    )

                content_type = (
                    response.headers
                    .get("content-type", "")
                    .split(";", 1)[0]
                    .strip()
                    .lower()
                )

                if not (
                    content_type == "application/json"
                    or content_type.endswith("+json")
                ):

                    return failure(
                        "invalid_content_type",
                        "External API must return JSON",
                    )

                encoding = (
                    response.headers
                    .get("content-encoding", "identity")
                    .strip()
                    .lower()
                )

                if encoding != "identity":

                    return failure(
                        "unsupported_encoding",
                        "Compressed responses are not supported",
                    )

                body = bytearray()

                for chunk in response.iter_bytes(
                    chunk_size=65536
                ):

                    if (
                        perf_counter() - started
                        > connection.timeout_seconds
                    ):

                        return failure(
                            "request_timeout",
                            "Response exceeded the time budget",
                        )

                    if (
                        len(body) + len(chunk)
                        > MAX_RESPONSE_BYTES
                    ):

                        return failure(
                            "response_too_large",
                            "Response exceeds the 2 MB limit",
                        )

                    body.extend(chunk)

                duration = perf_counter() - started

                if duration > connection.timeout_seconds:

                    return failure(
                        "request_timeout",
                        "Response exceeded the time budget",
                    )

    except httpx.TimeoutException:

        return failure(
            "request_timeout",
            "External API request timed out",
        )

    except httpx.ConnectError:

        return failure(
            "connection_failed",
            "Could not connect to the external API",
        )

    except httpx.RequestError:

        return failure(
            "network_error",
            "External API communication failed",
        )

    try:

        payload = json.loads(
            body,
            parse_constant=reject_json_constant,
        )

    except (
        ValueError,
        UnicodeDecodeError,
        RecursionError,
    ):

        return failure(
            "invalid_json",
            "External API returned invalid JSON",
        )

    try:

        trace = normalize_external_response(
            question=question,
            payload=payload,
            mapping=connection.response_mapping,
            reference_answer=reference_answer,
            relevant_context_ids=relevant_context_ids,
            request_duration_seconds=duration,
        )

    except ExternalAdapterError as error:

        return failure(
            "response_mapping_error",
            str(error),
        )

    return ExternalHTTPResult(
        success=True,
        http_status_code=status_code,
        request_duration_seconds=duration,
        trace=trace,
    )