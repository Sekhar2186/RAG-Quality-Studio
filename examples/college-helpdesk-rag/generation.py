
import json
import math
import time

from dataclasses import dataclass

import httpx

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
)

from retrieval import RetrievedDocument


OLLAMA_URL = "http://127.0.0.1:11434/api/chat"

DEFAULT_MODEL = "qwen2.5:1.5b"

GENERATION_VERSION = "2.0"

ABSTENTION_MESSAGE = (
    "I could not find sufficient information "
    "in the available college policies "
    "to answer this question."
)


SYSTEM_PROMPT = """
You are a college policy question-answering assistant.

Answer using only the supplied evidence.

Give a direct answer in one or two short sentences.
Include important conditions stated in the evidence.
Cite only evidence IDs that support your answer.
Do not add greetings, suggestions or follow-up offers.

If the evidence does not answer the question,
return null as the answer and an empty citation list.

Example of an answer:
{"answer":"The fee is 500 rupees.","citation_ids":["fee_policy"]}

Example of insufficient evidence:
{"answer":null,"citation_ids":[]}

Return only the required JSON object.
""".strip()


class GenerationError(RuntimeError):

    def __init__(
        self,
        code: str,
        message: str,
    ):
        super().__init__(message)
        self.code = code


class ModelAnswer(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    answer: str | None = Field(
        max_length=1000,
    )

    citation_ids: list[str] = Field(
        max_length=10,
    )

    @property
    def status(self) -> str:

        return (
            "abstained"
            if self.answer is None
            else "answered"
        )


@dataclass(frozen=True)
class GenerationResult:

    answer: str
    citation_ids: tuple[str, ...]
    status: str
    model: str
    generation_time_seconds: float
    model_invoked: bool

    def to_dict(self) -> dict:

        return {
            "answer": self.answer,
            "citation_ids": list(
                self.citation_ids
            ),
            "status": self.status,
            "model": self.model,
            "generation_time_seconds": (
                self.generation_time_seconds
            ),
            "model_invoked": self.model_invoked,
        }


def validate_question(
    question: str,
) -> str:

    if (
        not isinstance(question, str)
        or not question.strip()
    ):
        raise ValueError(
            "Question must be a non-empty string"
        )

    question = question.strip()

    if len(question) > 10000:

        raise ValueError(
            "Question exceeds maximum length"
        )

    return question


def validate_contexts(
    contexts: list[RetrievedDocument],
) -> None:

    if not isinstance(contexts, list):

        raise ValueError(
            "Contexts must be a list"
        )

    if len(contexts) > 100:

        raise ValueError(
            "Too many retrieved contexts"
        )

    seen_ids = set()

    for context in contexts:

        if not isinstance(
            context,
            RetrievedDocument,
        ):
            raise ValueError(
                "Invalid retrieved document"
            )

        if (
            not isinstance(context.id, str)
            or not context.id.strip()
            or not isinstance(context.text, str)
            or not context.text.strip()
        ):
            raise ValueError(
                "Context ID and text are required"
            )

        if context.id in seen_ids:

            raise ValueError(
                "Duplicate context ID"
            )

        seen_ids.add(context.id)


def build_messages(
    question: str,
    contexts: list[RetrievedDocument],
) -> list[dict]:

    question = validate_question(question)

    validate_contexts(contexts)

    evidence = [
        {
            "id": context.id,
            "text": context.text,
        }
        for context in contexts
    ]

    payload = {
        "question": question,
        "evidence": evidence,
    }

    content = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
    )

    if len(content) > 24000:

        raise ValueError(
            "Prompt exceeds configured size limit"
        )

    return [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": content,
        },
    ]


def parse_model_answer(
    content: str,
    allowed_ids: set[str],
) -> ModelAnswer:

    try:

        answer = ModelAnswer.model_validate_json(
            content
        )

    except ValidationError as error:

        raise GenerationError(
            "invalid_model_output",
            "Model did not return valid structured JSON",
        ) from error

    citations = answer.citation_ids

    if len(citations) != len(set(citations)):

        raise GenerationError(
            "duplicate_citations",
            "Model returned duplicate citation IDs",
        )

    if any(
        citation not in allowed_ids
        for citation in citations
    ):

        raise GenerationError(
            "invalid_citations",
            "Model cited evidence that was not retrieved",
        )

    if answer.answer is None:

        if citations:

            raise GenerationError(
                "invalid_abstention",
                "Abstained response contains citations",
            )

        return answer

    answer.answer = answer.answer.strip()

    if not answer.answer:

        raise GenerationError(
            "empty_answer",
            "Model returned an empty answer",
        )

    if not citations:

        raise GenerationError(
            "missing_citations",
            "Answered response contains no citations",
        )

    return answer


class OllamaGenerator:

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = 90.0,
        transport: httpx.BaseTransport | None = None,
    ):

        if (
            not isinstance(model, str)
            or not model.strip()
        ):
            raise ValueError(
                "Model name is required"
            )

        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(
                timeout_seconds,
                (int, float),
            )
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > 300
        ):
            raise ValueError(
                "Timeout must be between 0 and 300 seconds"
            )

        self.model = model.strip()

        self.timeout_seconds = float(
            timeout_seconds
        )

        self.transport = transport

    def generate(
        self,
        question: str,
        contexts: list[RetrievedDocument],
    ) -> GenerationResult:

        question = validate_question(question)

        validate_contexts(contexts)

        if not contexts:

            return GenerationResult(
                answer=ABSTENTION_MESSAGE,
                citation_ids=(),
                status="abstained",
                model=self.model,
                generation_time_seconds=0.0,
                model_invoked=False,
            )

        messages = build_messages(
            question,
            contexts,
        )

        request_payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": (
                ModelAnswer.model_json_schema()
            ),
            "keep_alive": "5m",
            "options": {
                "temperature": 0,
                "seed": 42,
                "num_ctx": 4096,
                "num_predict": 256,
                "repeat_penalty": 1.15,
            },
        }

        started_at = time.perf_counter()

        try:

            with httpx.Client(
                timeout=httpx.Timeout(
                    self.timeout_seconds,
                    connect=5.0,
                ),
                follow_redirects=False,
                trust_env=False,
                transport=self.transport,
            ) as client:

                response = client.post(
                    OLLAMA_URL,
                    json=request_payload,
                )

        except httpx.TimeoutException as error:

            raise GenerationError(
                "ollama_timeout",
                "Ollama generation timed out",
            ) from error

        except httpx.ConnectError as error:

            raise GenerationError(
                "ollama_connection_failed",
                "Could not connect to Ollama",
            ) from error

        except httpx.RequestError as error:

            raise GenerationError(
                "ollama_network_error",
                "Ollama request failed",
            ) from error

        duration = (
            time.perf_counter() - started_at
        )

        if response.status_code != 200:

            raise GenerationError(
                "ollama_http_error",
                f"Ollama returned HTTP "
                f"{response.status_code}",
            )

        try:

            payload = response.json()

        except ValueError as error:

            raise GenerationError(
                "invalid_ollama_response",
                "Ollama returned invalid JSON",
            ) from error

        if not isinstance(payload, dict):

            raise GenerationError(
                "invalid_ollama_response",
                "Ollama response must be an object",
            )

        if payload.get("done") is not True:

            raise GenerationError(
                "incomplete_generation",
                "Ollama did not complete generation",
            )

        if payload.get("done_reason") == "length":

            raise GenerationError(
                "truncated_generation",
                "Model reached its generation limit",
            )

        message = payload.get("message")

        if (
            not isinstance(message, dict)
            or not isinstance(
                message.get("content"),
                str,
            )
        ):

            raise GenerationError(
                "invalid_ollama_response",
                "Ollama response contains no model content",
            )

        parsed = parse_model_answer(
            message["content"],
            {
                context.id
                for context in contexts
            },
        )

        return GenerationResult(
            answer=(
                parsed.answer
                if parsed.answer is not None
                else ABSTENTION_MESSAGE
            ),
            citation_ids=tuple(
                parsed.citation_ids
            ),
            status=parsed.status,
            model=self.model,
            generation_time_seconds=duration,
            model_invoked=True,
        )
