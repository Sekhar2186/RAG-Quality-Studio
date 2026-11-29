import pytest
from unittest.mock import Mock

from app.services import faithfulness_service as service


@pytest.mark.parametrize(
    "answer, claim, expected_status, requires_review",
    [
        (
            "The laptop costs 45000 rupees.",
            "The laptop costs 35000 rupees.",
            "numerical_discrepancy",
            True,
        ),
        (
            "Attendance is 75%.",
            "Attendance is mandatory.",
            "numerical_discrepancy",
            True,
        ),
        (
            "The library is open.",
            "The library closes at 8 PM.",
            "numerical_discrepancy",
            True,
        ),
        (
            "The package weighs 2 kg.",
            "The package weighs 2000 grams.",
            "numerical_discrepancy",
            True,
        ),
        (
            "The salary is ₹1,50,000.",
            "The salary is 150000 rupees.",
            "no_discrepancy_detected",
            False,
        ),
        (
            "The laptop costs 45000 rupees.",
            "The laptop costs 45000 rupees.",
            "no_discrepancy_detected",
            False,
        ),
        (
            "Photography is prohibited.",
            "Photography is prohibited.",
            "not_applicable",
            False,
        ),
    ],
)
def test_numerical_audit_pipeline(
    monkeypatch,
    answer,
    claim,
    expected_status,
    requires_review,
):
    contexts = [
        {
            "id": "chunk_1",
            "text": claim,
        }
    ]

    extractor = Mock(return_value=[claim])

    verifier = Mock(
        return_value={
            "claim": claim,
            "verdict": "supported",
            "reason": "The evidence supports the extracted claim.",
        }
    )

    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        extractor,
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        verifier,
    )

    result = service.evaluate_faithfulness(
        answer,
        contexts,
    )

    audit = result["numerical_audit"]

    assert audit["status"] == expected_status
    assert audit["requires_review"] is requires_review

    assert result["faithfulness_score"] == 1.0

    extractor.assert_called_once_with(answer)
    verifier.assert_called_once_with(claim, contexts)


def test_empty_answer_numerical_audit():
    result = service.evaluate_faithfulness("", [])

    assert result["faithfulness_score"] is None
    assert result["numerical_audit"]["status"] == (
        "not_applicable"
    )
    assert result["numerical_audit"]["requires_review"] is False


def test_conversational_answer_numerical_audit(monkeypatch):
    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        Mock(return_value=[]),
    )

    verifier = Mock()

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        verifier,
    )

    result = service.evaluate_faithfulness(
        "Thank you.",
        [{"id": "chunk_1", "text": "Library rules."}],
    )

    assert result["faithfulness_score"] is None
    assert result["numerical_audit"]["status"] == (
        "not_applicable"
    )

    verifier.assert_not_called()
