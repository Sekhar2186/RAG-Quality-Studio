import pytest

from app.services.extraction_integrity_service import (
    assess_extraction_integrity,
    resolve_simple_confirmation,
)


@pytest.mark.parametrize(
    "question,answer,expected",
    [
        (
            "Is the minimum age 18 years?",
            "Yes",
            "the minimum age is 18 years",
        ),
        (
            "Is the fee 5000 rupees?",
            "Yes.",
            "the fee is 5000 rupees",
        ),
        (
            "Is the temperature 37.5 degrees?",
            "YES",
            "the temperature is 37.5 degrees",
        ),
        (
            "Is the minimum age 18 years?",
            "No",
            None,
        ),
        (
            "What is the minimum age?",
            "18 years",
            None,
        ),
        (
            "Is the fee 5000 rupees?",
            "Maybe",
            None,
        ),
        (
            "Is the age not 18 years?",
            "Yes",
            None,
        ),
        (
            "Is the fee at least 5000 rupees?",
            "Yes",
            None,
        ),
    ],
)
def test_confirmation_resolution(
    question, answer, expected
):
    assert resolve_simple_confirmation(
        question, answer
    ) == expected


@pytest.mark.parametrize(
    "question,answer,claims,review",
    [
        (
            "When does the library close?",
            "8 PM",
            ["The library closes at 8 PM."],
            False,
        ),
        (
            "When does the library close?",
            "8 PM",
            [
                "The library closes at 8 PM.",
                "Entertainment starts at 8 PM.",
            ],
            True,
        ),
        (
            "Which days is the library closed?",
            "Saturday and Sunday",
            [
                "The library is closed on Saturday.",
                "The library is closed on Sunday.",
            ],
            False,
        ),
        (
            "Is the minimum age 18 years?",
            "Yes",
            ["The minimum age is 18 years."],
            False,
        ),
        (
            "Is the minimum age 18 years?",
            "Yes",
            ["The minimum age is 21 years."],
            True,
        ),
        (
            "Is the minimum age 18 years?",
            "Yes",
            [
                "The minimum age is 18 years.",
                "Applicants pay 500 rupees.",
            ],
            True,
        ),
        (
            "What is the deadline?",
            "December 10",
            ["The deadline is December 10, 2028."],
            True,
        ),
        (
            "What is the fee?",
            "5000 rupees",
            ["A fee is required."],
            True,
        ),
        (
            "What is the fee?",
            "5000 rupees",
            [],
            True,
        ),
        (
            "What is the fee?",
            "I don't know.",
            [],
            False,
        ),
        (
            "What is the fee?",
            "I don't know.",
            ["The fee is 5000 rupees."],
            True,
        ),
        (
            "Can you help?",
            "Thank you.",
            [],
            False,
        ),
        (
            "Can you help?",
            "Hello",
            ["The office is open."],
            True,
        ),
        (
            "What is the fee?",
            "",
            [],
            False,
        ),
        (
            "What is the fee?",
            "",
            ["A fee exists."],
            True,
        ),
        (
            "What are the clinic hours?",
            "The clinic opens at 9 AM and closes at 5 PM.",
            [
                "The clinic opens at 9 AM.",
                "The clinic closes at 5 PM.",
            ],
            False,
        ),
    ],
)
def test_integrity_cases(
    question, answer, claims, review
):
    result = assess_extraction_integrity(
        question, answer, claims
    )

    assert result["requires_review"] is review


def test_inheritance_recorded():
    result = assess_extraction_integrity(
        "Is the minimum age 18 years?",
        "Yes",
        ["The minimum age is 18 years."],
    )

    assert result[
        "numerical_inheritance_used"
    ] is True


def test_inheritance_not_used_for_wrong_claim():
    result = assess_extraction_integrity(
        "Is the minimum age 18 years?",
        "Yes",
        ["The maximum age is 18 years."],
    )

    assert result[
        "numerical_inheritance_used"
    ] is False

    assert result["requires_review"] is True


def test_multiple_value_warning():
    result = assess_extraction_integrity(
        "Which days is the office closed?",
        "Monday and Tuesday",
        [
            "The office is closed on Monday.",
            "The office is closed on Tuesday.",
        ],
    )

    assert result["warnings"]
    assert result["requires_review"] is False


@pytest.mark.parametrize(
    "question,answer,claims",
    [
        (None, "Yes", []),
        ("Question?", None, []),
        ("Question?", "Yes", None),
        ("Question?", "Yes", [""]),
        ("Question?", "Yes", [123]),
        ("Question?", "Yes", "claim"),
    ],
)
def test_invalid_inputs(question, answer, claims):
    with pytest.raises(ValueError):
        assess_extraction_integrity(
            question, answer, claims
        )