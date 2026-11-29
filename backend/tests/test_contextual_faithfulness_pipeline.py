from copy import deepcopy

import pytest

from app.services import faithfulness_service as service

from app.services.faithfulness_reliability_service import (
    assess_faithfulness_reliability,
)


CONTEXTS = [
    {
        "id": "policy-1",
        "text": "The library closes at 8 PM.",
    }
]


def reliability(details):

    return assess_faithfulness_reliability(
        {
            "faithfulness_score": details[
                "faithfulness_score"
            ],
            "faithfulness_details": details,
            "evaluation_errors": [],
        },
        requested=True,
    )


def install_mock(
    monkeypatch,
    claims,
    verdicts=None,
):

    verdicts = verdicts or {}

    monkeypatch.setattr(
        service,
        "extract_question_aware_claims",
        lambda question, answer: claims,
    )

    def verify(claim, contexts):

        return {
            "claim": claim,
            "verdict": verdicts.get(
                claim,
                "supported",
            ),
            "reason": "Mock evidence verification.",
        }

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        verify,
    )


def test_contextual_extraction(monkeypatch):

    received = {}

    def extract(question, answer):

        received["question"] = question
        received["answer"] = answer

        return [
            "The library closes at 8 PM."
        ]

    monkeypatch.setattr(
        service,
        "extract_question_aware_claims",
        extract,
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        lambda claim, contexts: {
            "claim": claim,
            "verdict": "supported",
            "reason": "Evidence confirms closing time.",
        },
    )

    result = service.evaluate_contextual_faithfulness(
        "When does the library close?",
        "8 PM",
        CONTEXTS,
    )

    assert received == {
        "question": "When does the library close?",
        "answer": "8 PM",
    }

    assert result["faithfulness_score"] == 1.0
    assert result["total_claims"] == 1
    assert result["question_aware"] is True
    assert result["requires_review"] is False


@pytest.mark.parametrize(
    "answer",
    [
        "",
        " ",
        "Hello",
        "Thank you.",
        "I don't know.",
        "Insufficient information.",
        "Unknown",
        "Please clarify your question.",
    ],
)
def test_nonfactual_detection(
    monkeypatch,
    answer,
):

    def forbidden(*args, **kwargs):

        pytest.fail(
            "AI must not be called for this response."
        )

    monkeypatch.setattr(
        service,
        "extract_question_aware_claims",
        forbidden,
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        forbidden,
    )

    result = service.evaluate_contextual_faithfulness(
        "What is the policy?",
        answer,
        CONTEXTS,
    )

    assert result["faithfulness_score"] is None
    assert result["total_claims"] == 0
    assert result["claims"] == []
    assert result["requires_review"] is False

    assert reliability(result)["status"] == (
        "not_applicable"
    )


@pytest.mark.parametrize(
    "verdict,expected_score",
    [
        ("supported", 1.0),
        ("contradicted", 0.0),
        ("not_enough_information", 0.0),
    ],
)
def test_single_claim_verdict(
    monkeypatch,
    verdict,
    expected_score,
):

    claim = "The library closes at 8 PM."

    install_mock(
        monkeypatch,
        [claim],
        {claim: verdict},
    )

    result = service.evaluate_contextual_faithfulness(
        "When does the library close?",
        "8 PM",
        CONTEXTS,
    )

    assert result["faithfulness_score"] == expected_score

    assert reliability(result)[
        "usable_for_diagnosis"
    ] is True


def test_mixed_claims(monkeypatch):

    claims = [
        "The hotel has a pool.",
        "The hotel has a gym.",
        "The hotel has free parking.",
    ]

    install_mock(
        monkeypatch,
        claims,
        {
            claims[0]: "supported",
            claims[1]: "contradicted",
            claims[2]: "not_enough_information",
        },
    )

    result = service.evaluate_contextual_faithfulness(
        "What facilities are available?",
        "The hotel has a pool, a gym and free parking.",
        CONTEXTS,
    )

    assert result["total_claims"] == 3
    assert result["supported_claims"] == 1
    assert result["contradicted_claims"] == 1
    assert result["unverifiable_claims"] == 1
    assert result["faithfulness_score"] == 0.3333


def test_unexpected_expansion_excluded(monkeypatch):

    install_mock(
        monkeypatch,
        [
            "The library closes at 8 PM.",
            "Entertainment starts at 8 PM.",
        ],
    )

    result = service.evaluate_contextual_faithfulness(
        "When does the library close?",
        "8 PM",
        CONTEXTS,
    )

    assert result["faithfulness_score"] == 1.0
    assert result["requires_review"] is True

    assessed = reliability(result)

    assert assessed["status"] == "requires_review"
    assert assessed["diagnostic_score"] is None
    assert assessed["usable_for_diagnosis"] is False


def test_numerical_inheritance(monkeypatch):

    install_mock(
        monkeypatch,
        ["The minimum age is 18 years."],
    )

    result = service.evaluate_contextual_faithfulness(
        "Is the minimum age 18 years?",
        "Yes",
        [
            {
                "id": "age-policy",
                "text": "The minimum age is 18 years.",
            }
        ],
    )

    assert result["extraction_integrity"][
        "numerical_inheritance_used"
    ] is True

    assert result["requires_review"] is False


def test_invalid_numerical_inheritance(monkeypatch):

    install_mock(
        monkeypatch,
        ["The minimum age is 21 years."],
    )

    result = service.evaluate_contextual_faithfulness(
        "Is the minimum age 18 years?",
        "Yes",
        CONTEXTS,
    )

    assert result["requires_review"] is True
    assert reliability(result)["diagnostic_score"] is None


def test_introduced_year(monkeypatch):

    install_mock(
        monkeypatch,
        ["The deadline is December 10, 2028."],
    )

    result = service.evaluate_contextual_faithfulness(
        "What is the deadline?",
        "December 10",
        CONTEXTS,
    )

    assert result["numerical_audit"][
        "requires_review"
    ] is True

    assert reliability(result)["diagnostic_score"] is None


def test_multiple_short_values(monkeypatch):

    install_mock(
        monkeypatch,
        [
            "The library is closed on Saturday.",
            "The library is closed on Sunday.",
        ],
    )

    result = service.evaluate_contextual_faithfulness(
        "Which days is the library closed?",
        "Saturday and Sunday",
        CONTEXTS,
    )

    assert result["total_claims"] == 2
    assert result["requires_review"] is False


def test_missing_claims_require_review(monkeypatch):

    install_mock(monkeypatch, [])

    result = service.evaluate_contextual_faithfulness(
        "When does the library close?",
        "8 PM",
        CONTEXTS,
    )

    assert result["faithfulness_score"] is None
    assert result["requires_review"] is True

    assert reliability(result)["status"] == (
        "requires_review"
    )


def test_question_not_used_as_evidence(monkeypatch):

    received_contexts = []

    monkeypatch.setattr(
        service,
        "extract_question_aware_claims",
        lambda question, answer: [
            "The minimum age is 18 years."
        ],
    )

    def verify(claim, contexts):

        received_contexts.extend(contexts)

        return {
            "claim": claim,
            "verdict": "not_enough_information",
            "reason": "Evidence does not mention age.",
        }

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        verify,
    )

    result = service.evaluate_contextual_faithfulness(
        "Is the minimum age 18 years?",
        "Yes",
        CONTEXTS,
    )

    assert received_contexts == CONTEXTS
    assert result["question_used_as_evidence"] is False
    assert result["faithfulness_score"] == 0.0


def test_missing_evidence(monkeypatch):

    def forbidden(*args, **kwargs):

        pytest.fail(
            "Extraction should not run without evidence."
        )

    monkeypatch.setattr(
        service,
        "extract_question_aware_claims",
        forbidden,
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Retrieved evidence is required",
    ):

        service.evaluate_contextual_faithfulness(
            "What is the fee?",
            "500 rupees",
            [],
        )


@pytest.mark.parametrize(
    "question",
    [None, "", " ", 123],
)
def test_invalid_question(question):

    with pytest.raises(service.FaithfulnessError):

        service.evaluate_contextual_faithfulness(
            question,
            "8 PM",
            CONTEXTS,
        )


def test_invalid_answer():

    with pytest.raises(service.FaithfulnessError):

        service.evaluate_contextual_faithfulness(
            "What is the fee?",
            None,
            CONTEXTS,
        )


def test_verifier_modified_claim(monkeypatch):

    install_mock(
        monkeypatch,
        ["The library closes at 8 PM."],
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        lambda claim, contexts: {
            "claim": "The library closes at 9 PM.",
            "verdict": "supported",
            "reason": "Mock response.",
        },
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Judge modified",
    ):

        service.evaluate_contextual_faithfulness(
            "When does the library close?",
            "8 PM",
            CONTEXTS,
        )


def test_invalid_verdict(monkeypatch):

    claim = "The library closes at 8 PM."

    install_mock(
        monkeypatch,
        [claim],
        {claim: "unknown"},
    )

    with pytest.raises(service.FaithfulnessError):

        service.evaluate_contextual_faithfulness(
            "When does the library close?",
            "8 PM",
            CONTEXTS,
        )


@pytest.fixture
def valid_details(monkeypatch):

    install_mock(
        monkeypatch,
        ["The library closes at 8 PM."],
    )

    return service.evaluate_contextual_faithfulness(
        "When does the library close?",
        "8 PM",
        CONTEXTS,
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("total_claims", 2),
        ("supported_claims", 0),
        ("contradicted_claims", 1),
        ("unverifiable_claims", 1),
        ("faithfulness_score", 0.5),
        ("claims", []),
        ("extraction_integrity", None),
        ("extraction_integrity", {}),
        ("requires_review", True),
    ],
)
def test_inconsistent_details_excluded(
    valid_details,
    field,
    value,
):

    details = deepcopy(valid_details)

    details[field] = value

    assessed = reliability(details)

    assert assessed["status"] == "requires_review"
    assert assessed["diagnostic_score"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("method", "unknown"),
        ("status", "unknown"),
        ("requires_review", True),
        ("requires_review", None),
        ("claim_count", 5),
        ("numerical_audit", {}),
    ],
)
def test_invalid_integrity_excluded(
    valid_details,
    field,
    value,
):

    details = deepcopy(valid_details)

    details["extraction_integrity"][field] = value

    assessed = reliability(details)

    assert assessed["status"] == "requires_review"
    assert assessed["usable_for_diagnosis"] is False


def test_valid_contextual_reliability(
    valid_details,
):

    assessed = reliability(valid_details)

    assert assessed["status"] == "provisional"
    assert assessed["raw_score"] == 1.0
    assert assessed["diagnostic_score"] == 1.0
    assert assessed["usable_for_diagnosis"] is True
    assert assessed["requires_review"] is False