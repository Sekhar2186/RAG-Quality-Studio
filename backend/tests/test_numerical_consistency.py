import pytest
from decimal import Decimal

from app.services.numerical_consistency_service import (
    extract_numerical_values,
)

from app.services.numerical_audit_service import (
    audit_numerical_consistency,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Price is 45000 rupees.", ["45000"]),
        ("Price is ₹45,000.", ["45000"]),
        ("Attendance is 75%.", ["75"]),
        ("Clinic opens at 9 AM.", ["9"]),
        ("Weight is 2.5 kilograms.", ["2.5"]),
        ("Weight is 25 kilograms.", ["25"]),
        ("Temperature is -5 degrees.", ["-5"]),
        ("Temperature is +10 degrees.", ["10"]),
        ("There are 3,000 students.", ["3000"]),
        ("Opens at 9 AM and closes at 5 PM.", ["9", "5"]),
        ("Weight is 2000 grams.", ["2000"]),
        ("Discount is 12.50%.", ["12.50"]),
        ("Photography is prohibited.", []),
        ("Thank you for your question.", []),
        ("", []),
        ("Salary is ₹1,50,000.", ["150000"]),
        ("Budget is ₹12,34,567.", ["1234567"]),
        ("Weight is 2.5kg.", ["2.5"]),
        ("Distance is 10km.", ["10"]),
        ("Value is 1e3.", ["1000"]),
        ("Value is 2.5e-3.", ["0.0025"]),
        ("Value is 0.005.", ["0.005"]),
        ("Probability is .75.", ["0.75"]),
        ("Temperature is −5 degrees.", ["-5"]),
        ("Software version is 2.1.3.", []),
        ("There are twenty students.", []),
        ("Value is -0.25.", ["-0.25"]),
        ("Population is 1,234,567.", ["1234567"]),
    ],
)
def test_numerical_extraction(text, expected):
    assert extract_numerical_values(text) == [
        Decimal(value) for value in expected
    ]


@pytest.mark.parametrize(
    "answer, claims",
    [
        (
            "Price is 45000 rupees.",
            ["Price is 45000 rupees."],
        ),
        (
            "Price is ₹45,000.",
            ["Price is 45000 rupees."],
        ),
        (
            "Salary is ₹1,50,000.",
            ["Salary is 150000 rupees."],
        ),
        (
            "Value is 1e3.",
            ["Value is 1000."],
        ),
    ],
)
def test_preserved_numerical_values(answer, claims):
    result = audit_numerical_consistency(answer, claims)

    assert result["status"] == "no_discrepancy_detected"
    assert result["requires_review"] is False
    assert result["missing_values"] == []
    assert result["introduced_values"] == []


@pytest.mark.parametrize(
    "answer, claims, missing, introduced",
    [
        (
            "Price is 45000 rupees.",
            ["Price is 35000 rupees."],
            ["45000"],
            ["35000"],
        ),
        (
            "Attendance is 75%.",
            ["Attendance is mandatory."],
            ["75"],
            [],
        ),
        (
            "Clinic opens at 9 AM.",
            ["Clinic opens at 11 AM."],
            ["9"],
            ["11"],
        ),
        (
            "Weight is 2 kg.",
            ["Weight is 2000 grams."],
            ["2"],
            ["2000"],
        ),
        (
            "Temperature is −5 degrees.",
            ["Temperature is 5 degrees."],
            ["-5"],
            ["5"],
        ),
        (
            "Opens at 9 AM and closes at 5 PM.",
            ["Opens at 9 AM."],
            ["5"],
            [],
        ),
        (
            "The library is open.",
            ["The library closes at 8 PM."],
            [],
            ["8"],
        ),
    ],
)
def test_numerical_discrepancy(
    answer, claims, missing, introduced
):
    result = audit_numerical_consistency(answer, claims)

    assert result["status"] == "numerical_discrepancy"
    assert result["requires_review"] is True
    assert result["missing_values"] == missing
    assert result["introduced_values"] == introduced


def test_no_numerical_content():
    result = audit_numerical_consistency(
        "Photography is prohibited.",
        ["Photography is prohibited."],
    )

    assert result["status"] == "not_applicable"
    assert result["requires_review"] is False


def test_number_assignment_limitation():
    result = audit_numerical_consistency(
        "Alice has 10 books and Bob has 20 books.",
        ["Alice has 20 books and Bob has 10 books."],
    )

    assert result["status"] == "no_discrepancy_detected"
    assert "Factual equivalence has not been established" in (
        result["reason"]
    )


@pytest.mark.parametrize("text", [None, 123, []])
def test_invalid_extraction_input(text):
    with pytest.raises(ValueError):
        extract_numerical_values(text)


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
def test_invalid_audit_input(answer, claims):
    with pytest.raises(ValueError):
        audit_numerical_consistency(answer, claims)
