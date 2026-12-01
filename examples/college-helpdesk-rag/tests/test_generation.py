
import json

import httpx
import pytest

from generation import (
    ABSTENTION_MESSAGE,
    GenerationError,
    OllamaGenerator,
    build_messages,
    parse_model_answer,
)

from retrieval import RetrievedDocument


@pytest.fixture
def contexts():

    return [
        RetrievedDocument(
            id="attendance_policy",
            title="Attendance Policy",
            category="academics",
            text=(
                "Students must maintain "
                "75% attendance."
            ),
            score=0.8,
        ),
        RetrievedDocument(
            id="leave_policy",
            title="Academic Leave",
            category="academics",
            text=(
                "Approved leave does not "
                "automatically waive attendance."
            ),
            score=0.3,
        ),
    ]


def valid_answer():

    return {
        
        "answer": "75%",
        "citation_ids": [
            "attendance_policy"
        ],
    }


def model_response(answer=None):

    return {
        "done": True,
        "done_reason": "stop",
        "message": {
            "role": "assistant",
            "content": json.dumps(
                valid_answer()
                if answer is None
                else answer
            ),
        },
    }


def generator_for(payload, status=200):

    def handler(request):

        return httpx.Response(
            status,
            json=payload,
        )

    return OllamaGenerator(
        transport=httpx.MockTransport(
            handler
        )
    )


def test_successful_generation(contexts):

    generator = generator_for(
        model_response()
    )

    result = generator.generate(
        "Minimum attendance?",
        contexts,
    )

    assert result.answer == "75%"

    assert result.citation_ids == (
        "attendance_policy",
    )

    assert result.status == "answered"
    assert result.model_invoked is True
    assert result.generation_time_seconds >= 0


def test_no_evidence_skips_model():

    def handler(request):

        pytest.fail(
            "Model should not be invoked"
        )

    generator = OllamaGenerator(
        transport=httpx.MockTransport(
            handler
        )
    )

    result = generator.generate(
        "Unknown question",
        [],
    )

    assert result.status == "abstained"
    assert result.answer == ABSTENTION_MESSAGE
    assert result.citation_ids == ()
    assert result.model_invoked is False
    assert result.generation_time_seconds == 0


def test_model_abstention(contexts):

    generator = generator_for(
        model_response({
            
            "answer": None,
            "citation_ids": [],
        })
    )

    result = generator.generate(
        "Unknown policy?",
        contexts,
    )

    assert result.status == "abstained"
    assert result.answer == ABSTENTION_MESSAGE
    assert result.model_invoked is True


def test_prompt_contains_question_and_evidence(
    contexts,
):

    messages = build_messages(
        "Minimum attendance?",
        contexts,
    )

    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"

    payload = json.loads(
        messages[1]["content"]
    )

    assert set(payload) == {
        "question",
        "evidence",
    }

    assert payload["question"] == (
        "Minimum attendance?"
    )

    assert len(payload["evidence"]) == 2

    assert payload["evidence"][0]["id"] == (
        "attendance_policy"
    )

    assert payload["evidence"][0]["text"] == (
        contexts[0].text
    )


def test_actual_request_configuration(contexts):

    def handler(request):

        assert request.method == "POST"

        assert str(request.url) == (
            "http://127.0.0.1:11434/api/chat"
        )

        payload = json.loads(
            request.content
        )

        assert payload["model"] == (
            "qwen2.5:1.5b"
        )

        assert payload["stream"] is False

        assert payload["options"][
            "temperature"
        ] == 0

        assert payload["options"][
            "num_ctx"
        ] == 4096

        assert payload["options"][
            "num_predict"
        ] == 256

        assert "format" in payload

        user_payload = json.loads(
            payload["messages"][1]["content"]
        )

        assert set(user_payload) == {
            "question",
            "evidence",
        }

        return httpx.Response(
            200,
            json=model_response(),
        )

    generator = OllamaGenerator(
        transport=httpx.MockTransport(
            handler
        )
    )

    generator.generate(
        "Minimum attendance?",
        contexts,
    )


@pytest.mark.parametrize(
    "answer, expected_code",
    [
        (
            {
                
                "answer": "75%",
                "citation_ids": ["invented_id"],
            },
            "invalid_citations",
        ),
        (
            {
                
                "answer": "75%",
                "citation_ids": [],
            },
            "missing_citations",
        ),
        (
            {
                
                "answer": "75%",
                "citation_ids": [
                    "attendance_policy",
                    "attendance_policy",
                ],
            },
            "duplicate_citations",
        ),
        (
            {
                
                "answer": None,
                "citation_ids": [
                    "attendance_policy"
                ],
            },
            "invalid_abstention",
        ),
        (
            {
                
                "answer": "   ",
                "citation_ids": [
                    "attendance_policy"
                ],
            },
            "empty_answer",
        ),
        (
            {
                "status": "unknown",
                "answer": "75%",
                "citation_ids": [],
            },
            "invalid_model_output",
        ),
        (
            {
                
                "answer": 75,
                "citation_ids": [],
            },
            "invalid_model_output",
        ),
        (
            {
                
                "answer": "75%",
            },
            "invalid_model_output",
        ),
        (
            {
                **valid_answer(),
                "unexpected": True,
            },
            "invalid_model_output",
        ),
    ],
)
def test_invalid_model_answers(
    answer,
    expected_code,
):

    with pytest.raises(
        GenerationError
    ) as error:

        parse_model_answer(
            json.dumps(answer),
            {"attendance_policy"},
        )

    assert error.value.code == expected_code


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not JSON",
        "[]",
        "null",
        "```json\n{}\n```",
    ],
)
def test_invalid_structured_output(content):

    with pytest.raises(
        GenerationError
    ) as error:

        parse_model_answer(
            content,
            {"attendance_policy"},
        )

    assert error.value.code == (
        "invalid_model_output"
    )


@pytest.mark.parametrize(
    "status",
    [301, 400, 404, 429, 500, 503],
)
def test_ollama_http_errors(
    contexts,
    status,
):

    generator = generator_for(
        {"error": "Test error"},
        status=status,
    )

    with pytest.raises(
        GenerationError
    ) as error:

        generator.generate(
            "Minimum attendance?",
            contexts,
        )

    assert error.value.code == (
        "ollama_http_error"
    )


@pytest.mark.parametrize(
    "exception_type, expected_code",
    [
        (
            httpx.ConnectError,
            "ollama_connection_failed",
        ),
        (
            httpx.ReadTimeout,
            "ollama_timeout",
        ),
        (
            httpx.ConnectTimeout,
            "ollama_timeout",
        ),
        (
            httpx.ReadError,
            "ollama_network_error",
        ),
    ],
)
def test_network_errors(
    contexts,
    exception_type,
    expected_code,
):

    def handler(request):

        raise exception_type(
            "Simulated failure",
            request=request,
        )

    generator = OllamaGenerator(
        transport=httpx.MockTransport(
            handler
        )
    )

    with pytest.raises(
        GenerationError
    ) as error:

        generator.generate(
            "Minimum attendance?",
            contexts,
        )

    assert error.value.code == expected_code


@pytest.mark.parametrize(
    "payload, expected_code",
    [
        (
            [],
            "invalid_ollama_response",
        ),
        (
            {},
            "incomplete_generation",
        ),
        (
            {"done": False},
            "incomplete_generation",
        ),
        (
            {"done": True},
            "invalid_ollama_response",
        ),
        (
            {
                "done": True,
                "message": {
                    "content": 123
                },
            },
            "invalid_ollama_response",
        ),
        (
            {
                **model_response(),
                "done_reason": "length",
            },
            "truncated_generation",
        ),
    ],
)
def test_invalid_ollama_envelopes(
    contexts,
    payload,
    expected_code,
):

    generator = generator_for(payload)

    with pytest.raises(
        GenerationError
    ) as error:

        generator.generate(
            "Minimum attendance?",
            contexts,
        )

    assert error.value.code == expected_code


def test_invalid_http_json(contexts):

    def handler(request):

        return httpx.Response(
            200,
            text="invalid JSON",
        )

    generator = OllamaGenerator(
        transport=httpx.MockTransport(
            handler
        )
    )

    with pytest.raises(
        GenerationError
    ) as error:

        generator.generate(
            "Minimum attendance?",
            contexts,
        )

    assert error.value.code == (
        "invalid_ollama_response"
    )


@pytest.mark.parametrize(
    "question",
    ["", "   ", None, 123, "a" * 10001],
)
def test_invalid_question(
    contexts,
    question,
):

    generator = OllamaGenerator()

    with pytest.raises(ValueError):

        generator.generate(
            question,
            contexts,
        )


def test_duplicate_context_ids(contexts):

    generator = OllamaGenerator()

    with pytest.raises(
        ValueError,
        match="Duplicate context ID",
    ):

        generator.generate(
            "Attendance?",
            [
                contexts[0],
                contexts[0],
            ],
        )


@pytest.mark.parametrize(
    "contexts",
    [None, "invalid", [123], [{}]],
)
def test_invalid_contexts(contexts):

    generator = OllamaGenerator()

    with pytest.raises(ValueError):

        generator.generate(
            "Attendance?",
            contexts,
        )


@pytest.mark.parametrize(
    "model",
    ["", "   ", None, 123],
)
def test_invalid_model(model):

    with pytest.raises(ValueError):

        OllamaGenerator(model=model)


@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        301,
        True,
        None,
        "90",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timeout(timeout):

    with pytest.raises(ValueError):

        OllamaGenerator(
            timeout_seconds=timeout
        )


def test_result_serialization(contexts):

    generator = generator_for(
        model_response()
    )

    result = generator.generate(
        "Attendance?",
        contexts,
    )

    payload = result.to_dict()

    assert payload["answer"] == "75%"

    assert payload["citation_ids"] == [
        "attendance_policy"
    ]

    assert payload["model"] == (
        "qwen2.5:1.5b"
    )

    json.dumps(
        payload,
        allow_nan=False,
    )



def test_simplified_schema():

    from generation import ModelAnswer

    schema = ModelAnswer.model_json_schema()

    assert set(schema["properties"]) == {
        "answer",
        "citation_ids",
    }

    assert set(schema["required"]) == {
        "answer",
        "citation_ids",
    }

    assert schema["additionalProperties"] is False


def test_derived_answered_status():

    result = parse_model_answer(
        json.dumps({
            "answer": "75%",
            "citation_ids": ["attendance_policy"],
        }),
        {"attendance_policy"},
    )

    assert result.status == "answered"


def test_derived_abstention_status():

    result = parse_model_answer(
        json.dumps({
            "answer": None,
            "citation_ids": [],
        }),
        {"attendance_policy"},
    )

    assert result.status == "abstained"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "answer": "75%",
            "citation_ids": ["attendance_policy"],
            "status": "answered",
        },
        {
            "answer": None,
            "citation_ids": [],
            "status": "abstained",
        },
        {
            "citation_ids": [],
        },
        {
            "answer": "a" * 1001,
            "citation_ids": ["attendance_policy"],
        },
        {
            "answer": "75%",
            "citation_ids": ["attendance_policy"] * 11,
        },
        {
            "answer": True,
            "citation_ids": [],
        },
    ],
)
def test_simplified_contract_rejects_invalid_fields(
    payload,
):

    with pytest.raises(GenerationError) as error:

        parse_model_answer(
            json.dumps(payload),
            {"attendance_policy"},
        )

    assert error.value.code == "invalid_model_output"


def test_optimized_request_configuration(contexts):

    def handler(request):

        payload = json.loads(request.content)

        assert payload["options"]["repeat_penalty"] == 1.15
        assert payload["options"]["seed"] == 42

        assert set(
            payload["format"]["properties"]
        ) == {
            "answer",
            "citation_ids",
        }

        return httpx.Response(
            200,
            json=model_response(),
        )

    generator = OllamaGenerator(
        transport=httpx.MockTransport(handler)
    )

    result = generator.generate(
        "Minimum attendance?",
        contexts,
    )

    assert result.status == "answered"


def test_prompt_evidence_contains_only_id_and_text(
    contexts,
):

    messages = build_messages(
        "Minimum attendance?",
        contexts,
    )

    payload = json.loads(messages[1]["content"])

    for evidence in payload["evidence"]:

        assert set(evidence) == {
            "id",
            "text",
        }


def test_null_answer_with_valid_citation_rejected():

    with pytest.raises(GenerationError) as error:

        parse_model_answer(
            json.dumps({
                "answer": None,
                "citation_ids": ["attendance_policy"],
            }),
            {"attendance_policy"},
        )

    assert error.value.code == "invalid_abstention"
