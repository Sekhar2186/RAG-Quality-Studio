import pytest

from unittest.mock import Mock

from app.services import (
    question_aware_extraction_service as service,
)

from app.services.question_aware_safeguard_service import (
    assess_question_aware_extraction,
)


def test_prompt_contains_question_and_answer():

    prompt = service.build_question_aware_prompt(
        "When does the clinic open?",
        "9 AM",
    )

    assert "When does the clinic open?" in prompt
    assert "9 AM" in prompt
    assert "question is NOT evidence" in prompt


def test_extract_valid_claim(monkeypatch):

    judge = Mock(
        return_value={
            "claims": [
                "The clinic opens at 9 AM."
            ]
        }
    )

    monkeypatch.setattr(
        service,
        "call_faithfulness_judge",
        judge,
    )

    result = service.extract_question_aware_claims(
        "When does the clinic open?",
        "9 AM",
    )

    assert result == [
        "The clinic opens at 9 AM."
    ]

    judge.assert_called_once()


def test_empty_answer_skips_judge(monkeypatch):

    judge = Mock()

    monkeypatch.setattr(
        service,
        "call_faithfulness_judge",
        judge,
    )

    result = service.extract_question_aware_claims(
        "What is the fee?",
        " ",
    )

    assert result == []

    judge.assert_not_called()


@pytest.mark.parametrize(
    "question",
    ["", " ", "\n", "\t"],
)
def test_empty_question_rejected(question):

    with pytest.raises(ValueError):

        service.extract_question_aware_claims(
            question,
            "5000 rupees",
        )


@pytest.mark.parametrize(
    "question,answer",
    [
        (None, "9 AM"),
        (123, "9 AM"),
        ("When?", None),
        ("When?", 123),
    ],
)
def test_invalid_input_types(question, answer):

    with pytest.raises(ValueError):

        service.extract_question_aware_claims(
            question,
            answer,
        )


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"claims": None},
        {"claims": "A claim"},
        {"claims": [None]},
        {"claims": [123]},
        {"claims": [""]},
        {"claims": [" "]},
        {"claims": [{}]},
        {"claims": ["Claim"] * 11},
    ],
)
def test_invalid_judge_output(
    monkeypatch,
    response,
):

    monkeypatch.setattr(
        service,
        "call_faithfulness_judge",
        Mock(return_value=response),
    )

    with pytest.raises(
        service.FaithfulnessError
    ):

        service.extract_question_aware_claims(
            "What is the answer?",
            "Example answer",
        )


def test_duplicate_claims_removed(monkeypatch):

    monkeypatch.setattr(
        service,
        "call_faithfulness_judge",
        Mock(
            return_value={
                "claims": [
                    "The clinic opens at 9 AM.",
                    "The clinic opens at 9 AM",
                    "THE CLINIC OPENS AT 9 AM.",
                ]
            }
        ),
    )

    result = service.extract_question_aware_claims(
        "When does the clinic open?",
        "9 AM",
    )

    assert len(result) == 1


def test_empty_claim_list_allowed(monkeypatch):

    monkeypatch.setattr(
        service,
        "call_faithfulness_judge",
        Mock(return_value={"claims": []}),
    )

    assert service.extract_question_aware_claims(
        "What is the fee?",
        "I don't know.",
    ) == []


def test_valid_short_answer():

    result = assess_question_aware_extraction(
        "When does the library close?",
        "8 PM",
        ["The library closes at 8 PM."],
    )

    assert result["requires_review"] is False
    assert result["short_answer"] is True


def test_short_answer_expansion_detected():

    result = assess_question_aware_extraction(
        "When does the library close?",
        "8 PM",
        [
            "The library closes at 8 PM.",
            "8 PM is a time for entertainment.",
        ],
    )

    assert result["requires_review"] is True


def test_introduced_number_detected():

    result = assess_question_aware_extraction(
        "What is the deadline?",
        "December 10",
        [
            "The deadline is December 10, 2028."
        ],
    )

    assert result["requires_review"] is True

    assert (
        result["numerical_audit"]["status"]
        == "numerical_discrepancy"
    )


def test_missing_number_detected():

    result = assess_question_aware_extraction(
        "What is the fee?",
        "5000 rupees",
        ["A fee is required."],
    )

    assert result["requires_review"] is True


@pytest.mark.parametrize(
    "answer",
    [
        "I don't know.",
        "I do not know.",
        "Insufficient information.",
        "Unknown.",
    ],
)
def test_recognized_abstention(answer):

    result = assess_question_aware_extraction(
        "What is the fee?",
        answer,
        [],
    )

    assert result["requires_review"] is False
    assert result["known_abstention"] is True


def test_abstention_with_invented_claim():

    result = assess_question_aware_extraction(
        "What is the fee?",
        "I don't know.",
        ["The fee is 5000 rupees."],
    )

    assert result["requires_review"] is True


def test_nonempty_answer_without_claims():

    result = assess_question_aware_extraction(
        "What is the fee?",
        "5000 rupees",
        [],
    )

    assert result["requires_review"] is True


def test_empty_answer_with_claims():

    result = assess_question_aware_extraction(
        "What is the fee?",
        "",
        ["A fee exists."],
    )

    assert result["requires_review"] is True


def test_empty_answer_without_claims():

    result = assess_question_aware_extraction(
        "What is the fee?",
        "",
        [],
    )

    assert result["requires_review"] is False


def test_multiple_claims_long_answer():

    result = assess_question_aware_extraction(
        "What are the clinic hours?",
        "The clinic opens at 9 AM and closes at 5 PM.",
        [
            "The clinic opens at 9 AM.",
            "The clinic closes at 5 PM.",
        ],
    )

    assert result["requires_review"] is False


def test_introduced_tokens_recorded():

    result = assess_question_aware_extraction(
        "When does the library close?",
        "8 PM",
        [
            "The library closes at 8 PM permanently."
        ],
    )

    assert "permanently" in result[
        "introduced_tokens"
    ]


def test_legitimate_short_multiple_claims_flagged():

    result = assess_question_aware_extraction(
        "Which days is the library closed?",
        "Saturday and Sunday",
        [
            "The library is closed on Saturday.",
            "The library is closed on Sunday.",
        ],
    )

    assert result["requires_review"] is True


def test_number_inherited_from_question_flagged():

    result = assess_question_aware_extraction(
        "Is the minimum age 18 years?",
        "Yes",
        ["The minimum age is 18 years."],
    )

    assert result["requires_review"] is True