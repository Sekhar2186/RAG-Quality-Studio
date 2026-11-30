from typing import Any

from pydantic import ValidationError

from app.schemas.external_connection import (
    RequestMapping,
    ResponseMapping,
)

from app.schemas.external_rag import (
    ExternalRAGTrace,
)


class ExternalAdapterError(ValueError):
    pass


MISSING = object()


def build_external_request(
    question: str,
    mapping: RequestMapping,
) -> dict:

    if not isinstance(question, str):

        raise ExternalAdapterError(
            "Question must be a string"
        )

    if not question.strip():

        raise ExternalAdapterError(
            "Question cannot be blank"
        )

    if len(question) > 10000:

        raise ExternalAdapterError(
            "Question exceeds the maximum length"
        )

    return {
        mapping.question_field: question
    }


def resolve_response_path(
    payload: Any,
    path: str | None,
) -> Any:

    if path is None:
        return MISSING

    segments = path.split(".")

    if any(not segment for segment in segments):

        raise ExternalAdapterError(
            "Invalid response mapping path"
        )

    current = payload

    for segment in segments:

        if not isinstance(current, dict):

            raise ExternalAdapterError(
                f"Cannot traverse response path: {path}"
            )

        if segment not in current:
            return MISSING

        current = current[segment]

    return current


def normalize_contexts(
    value: Any,
    mapping: ResponseMapping,
) -> list[dict] | None:

    if value is MISSING or value is None:
        return None

    if not isinstance(value, list):

        raise ExternalAdapterError(
            "Retrieved contexts must be a list"
        )

    contexts = []

    for index, item in enumerate(value):

        if not isinstance(item, dict):

            raise ExternalAdapterError(
                f"Context {index} must be an object"
            )

        context_id = item.get(
            mapping.context_id_field
        )

        context_text = item.get(
            mapping.context_text_field
        )

        if not isinstance(context_id, str):

            raise ExternalAdapterError(
                f"Context {index} has an invalid ID"
            )

        if not isinstance(context_text, str):

            raise ExternalAdapterError(
                f"Context {index} has invalid text"
            )

        context = {
            "id": context_id,
            "text": context_text,
        }

        if mapping.context_score_field is not None:

            score = item.get(
                mapping.context_score_field
            )

            if score is not None:

                if (
                    isinstance(score, bool)
                    or not isinstance(score, (int, float))
                ):

                    raise ExternalAdapterError(
                        f"Context {index} has an invalid score"
                    )

                context["score"] = score

        contexts.append(context)

    return contexts


def normalize_citations(
    value: Any,
) -> list[str] | None:

    if value is MISSING or value is None:
        return None

    if not isinstance(value, list):

        raise ExternalAdapterError(
            "Citation IDs must be a list"
        )

    if any(
        not isinstance(item, str)
        or not item.strip()
        for item in value
    ):

        raise ExternalAdapterError(
            "Citation IDs must be non-blank strings"
        )

    return value


def normalize_generation_time(
    value: Any,
) -> float | None:

    if value is MISSING or value is None:
        return None

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
    ):

        raise ExternalAdapterError(
            "Generation time must be numeric"
        )

    return float(value)


def normalize_external_response(
    *,
    question: str,
    payload: dict,
    mapping: ResponseMapping,
    reference_answer: str | None = None,
    relevant_context_ids: list[str] | None = None,
    request_duration_seconds: float | None = None,
) -> ExternalRAGTrace:

    if not isinstance(payload, dict):

        raise ExternalAdapterError(
            "External response must be a JSON object"
        )

    answer = resolve_response_path(
        payload,
        mapping.answer_path,
    )

    if answer is MISSING:

        raise ExternalAdapterError(
            "Mapped answer field was not found"
        )

    if not isinstance(answer, str):

        raise ExternalAdapterError(
            "Generated answer must be a string"
        )

    contexts = normalize_contexts(
        resolve_response_path(
            payload,
            mapping.contexts_path,
        ),
        mapping,
    )

    citations = normalize_citations(
        resolve_response_path(
            payload,
            mapping.citations_path,
        )
    )

    generation_time = normalize_generation_time(
        resolve_response_path(
            payload,
            mapping.generation_time_path,
        )
    )

    metadata = {
        "collection_method": "live_http",
    }

    if request_duration_seconds is not None:

        metadata["request_duration_seconds"] = (
            request_duration_seconds
        )

    try:

        return ExternalRAGTrace(
            question=question,
            generated_answer=answer,
            reference_answer=reference_answer,
            retrieved_contexts=contexts,
            citation_ids=citations,
            relevant_context_ids=relevant_context_ids,
            generation_time_seconds=generation_time,
            metadata=metadata,
        )

    except ValidationError as error:

        raise ExternalAdapterError(
            "Normalized response failed trace validation"
        ) from error