
import pytest
from unittest.mock import Mock

from app.services import faithfulness_service as service


CONTEXTS = [
    {
        "id": "clinic-hours",
        "text": "The clinic opens at 9 AM and closes at 5 PM.",
    }
]


@pytest.mark.parametrize(
    "answer",
    [
        "All employees work remotely.",
        "Thank you. The library contains 5000 books.",
    ],
)
def test_uncertain_extraction_blocks_verification(
    monkeypatch, answer
):
    extractor = Mock(return_value=[])
    verifier = Mock()

    monkeypatch.setattr(
        service, "extract_atomic_claims", extractor
    )
    monkeypatch.setattr(
        service, "verify_single_claim", verifier
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Extraction completeness cannot",
    ):
        service.evaluate_faithfulness(answer, CONTEXTS)

    extractor.assert_called_once_with(answer)
    verifier.assert_not_called()


@pytest.mark.parametrize(
    "answer",
    [
        "Thank you for your question.",
        "Could you please clarify your question?",
        "I cannot find the information.",
    ],
)
def test_conversational_answer_has_no_score(
    monkeypatch, answer
):
    extractor = Mock(return_value=[])
    verifier = Mock()

    monkeypatch.setattr(
        service, "extract_atomic_claims", extractor
    )
    monkeypatch.setattr(
        service, "verify_single_claim", verifier
    )

    result = service.evaluate_faithfulness(
        answer, CONTEXTS
    )

    assert result["faithfulness_score"] is None
    assert result["total_claims"] == 0
    assert result["claims"] == []

    verifier.assert_not_called()


def test_mixed_claim_verdicts(monkeypatch):
    claims = [
        "The clinic opens at 9 AM.",
        "The clinic closes at 10 PM.",
        "The clinic offers free transport.",
    ]

    verifier = Mock(
        side_effect=[
            {
                "claim": claims[0],
                "verdict": "supported",
                "reason": "Opening time matches evidence.",
            },
            {
                "claim": claims[1],
                "verdict": "contradicted",
                "reason": "Evidence states 5 PM.",
            },
            {
                "claim": claims[2],
                "verdict": "not_enough_information",
                "reason": "Transport is not mentioned.",
            },
        ]
    )

    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        Mock(return_value=claims),
    )

    monkeypatch.setattr(
        service, "verify_single_claim", verifier
    )

    result = service.evaluate_faithfulness(
        " ".join(claims), CONTEXTS
    )

    assert result["faithfulness_score"] == 0.3333
    assert result["total_claims"] == 3
    assert result["supported_claims"] == 1
    assert result["contradicted_claims"] == 1
    assert result["unverifiable_claims"] == 1

    assert verifier.call_count == 3


def test_modified_claim_is_rejected(monkeypatch):
    original = "The clinic opens at 11 AM."

    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        Mock(return_value=[original]),
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        Mock(
            return_value={
                "claim": "The clinic opens at 9 AM.",
                "verdict": "supported",
                "reason": "Matches evidence.",
            }
        ),
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Judge modified the original claim",
    ):
        service.evaluate_faithfulness(
            original, CONTEXTS
        )


def test_harmless_punctuation_change(monkeypatch):
    original = "The clinic opens at 9 AM."

    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        Mock(return_value=[original]),
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        Mock(
            return_value={
                "claim": "The clinic opens at 9 AM",
                "verdict": "supported",
                "reason": "Matches evidence.",
            }
        ),
    )

    result = service.evaluate_faithfulness(
        original, CONTEXTS
    )

    assert result["faithfulness_score"] == 1.0
    assert result["claims"][0]["claim"] == original


def test_missing_evidence_blocks_extraction(monkeypatch):
    extractor = Mock()

    monkeypatch.setattr(
        service, "extract_atomic_claims", extractor
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Retrieved evidence is required",
    ):
        service.evaluate_faithfulness(
            "The clinic opens at 9 AM.",
            [],
        )

    extractor.assert_not_called()


def test_verification_failure_propagates(monkeypatch):
    claim = "The clinic opens at 9 AM."

    monkeypatch.setattr(
        service,
        "extract_atomic_claims",
        Mock(return_value=[claim]),
    )

    monkeypatch.setattr(
        service,
        "verify_single_claim",
        Mock(
            side_effect=service.FaithfulnessError(
                "Judge unavailable."
            )
        ),
    )

    with pytest.raises(
        service.FaithfulnessError,
        match="Judge unavailable",
    ):
        service.evaluate_faithfulness(
            claim, CONTEXTS
        )
