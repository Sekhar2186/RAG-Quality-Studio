
import pytest
from unittest.mock import Mock

from app.services import faithfulness_service as service

from app.services.claim_validation_service import (
    validate_claims,
)


def test_faithfulness_score(monkeypatch):
    claims = [
        "Attendance is 75%.",
        "The penalty is 500 rupees.",
    ]

    extractor = Mock(return_value=claims)

    def fake_verifier(claim, contexts):
        assert contexts[0]["text"] == (
            "Minimum attendance is 75%."
        )

        if claim == claims[0]:
            return {
                "claim": claim,
                "verdict": "supported",
                "reason": "The policy states 75%.",
            }

        if claim == claims[1]:
            return {
                "claim": claim,
                "verdict": "not_enough_information",
                "reason": "No penalty is mentioned.",
            }

        raise AssertionError("Unexpected claim.")

    verifier = Mock(side_effect=fake_verifier)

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

    answer = (
        "Attendance is 75% and "
        "the penalty is 500 rupees."
    )

    contexts = [
        {
            "id": "chunk_1",
            "text": "Minimum attendance is 75%.",
        }
    ]

    result = service.evaluate_faithfulness(
        generated_answer=answer,
        retrieved_contexts=contexts,
    )

    assert result["faithfulness_score"] == 0.5
    assert result["supported_claims"] == 1
    assert result["unverifiable_claims"] == 1
    assert result["contradicted_claims"] == 0
    assert result["total_claims"] == 2

    extractor.assert_called_once_with(answer)
    assert verifier.call_count == 2


def test_all_supported(monkeypatch):
    claim = "The library closes at 8 PM."

    extractor = Mock(return_value=[claim])

    verifier = Mock(
        return_value={
            "claim": claim,
            "verdict": "supported",
            "reason": "Confirmed by the policy.",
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

    contexts = [
        {
            "id": "chunk_2",
            "text": "Library closing time is 8 PM.",
        }
    ]

    result = service.evaluate_faithfulness(
        claim,
        contexts,
    )

    assert result["faithfulness_score"] == 1.0
    assert result["supported_claims"] == 1
    assert result["total_claims"] == 1

    extractor.assert_called_once_with(claim)
    verifier.assert_called_once_with(claim, contexts)


def test_no_factual_claims(monkeypatch):
    extractor = Mock(return_value=[])
    verifier = Mock()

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
        "I cannot find the information.",
        [
            {
                "id": "chunk_3",
                "text": "Attendance rules.",
            }
        ],
    )

    assert result["faithfulness_score"] is None
    assert result["total_claims"] == 0
    assert result["claims"] == []

    verifier.assert_not_called()


def test_invalid_judge_output():
    with pytest.raises(service.FaithfulnessError):
        validate_claims(
            {
                "claims": [
                    {
                        "claim": "Attendance is 75%.",
                        "verdict": "maybe",
                        "reason": "Unclear",
                    }
                ]
            }
        )


def test_missing_evidence(monkeypatch):
    extractor = Mock()
    verifier = Mock()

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

    with pytest.raises(
        service.FaithfulnessError,
        match="Retrieved evidence is required",
    ):
        service.evaluate_faithfulness(
            "Attendance is 75%.",
            [],
        )

    extractor.assert_not_called()
    verifier.assert_not_called()
