
import pytest

from app.services.extraction_safeguard_service import (
    assess_empty_extraction,
)


@pytest.mark.parametrize(
    "answer",
    [
        "All employees work remotely.",
        "The laptop costs 45000 rupees.",
        "Photography is not permitted.",
        "Alice manages Bob.",
        "Thank you. The library contains 5000 books.",
        "I cannot find the information. The fee is 5000 rupees.",
        "I appreciate your interest in this topic.",
    ],
)
def test_uncertain_empty_extraction(answer):
    result = assess_empty_extraction(answer, [])

    assert result["status"] == "extraction_uncertain"
    assert result["requires_review"] is True


@pytest.mark.parametrize(
    "answer",
    [
        "Thank you.",
        "Thank you for your question.",
        "Could you please clarify your question?",
        "I cannot find the information.",
        "  THANK YOU!  ",
        "Hello!",
    ],
)
def test_known_conversational_response(answer):
    result = assess_empty_extraction(answer, [])

    assert result["status"] == "no_factual_claims_expected"
    assert result["requires_review"] is False


@pytest.mark.parametrize("answer", ["", "   "])
def test_empty_answer(answer):
    result = assess_empty_extraction(answer, [])

    assert result["status"] == "empty_answer"
    assert result["requires_review"] is False


def test_nonempty_claims():
    result = assess_empty_extraction(
        "The clinic opens at 9 AM.",
        ["The clinic opens at 9 AM."],
    )

    assert result["status"] == "claims_present"
    assert result["requires_review"] is False


def test_partial_extraction_limitation():
    result = assess_empty_extraction(
        "The clinic opens at 9 AM and closes at 5 PM.",
        ["The clinic opens at 9 AM."],
    )

    assert result["status"] == "claims_present"
    assert result["requires_review"] is False
    assert "completeness has not been established" in result["reason"]


@pytest.mark.parametrize(
    "answer, claims",
    [
        (None, []),
        (123, []),
        ("Hello", None),
        ("Hello", "Hello"),
        ("Hello", [""]),
        ("Hello", ["   "]),
        ("Hello", [123]),
    ],
)
def test_invalid_inputs(answer, claims):
    with pytest.raises(ValueError):
        assess_empty_extraction(answer, claims)
