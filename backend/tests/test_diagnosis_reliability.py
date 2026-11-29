
from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.services.external_diagnosis_service import (
    diagnose_external_trace,
)

from app.services.faithfulness_reliability_service import (
    assess_faithfulness_reliability,
)


def create_trace():
    return SimpleNamespace(
        question="What is the laptop price?",
        generated_answer="The laptop costs 45000 rupees.",
        reference_answer="The laptop costs 45000 rupees.",
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "The laptop costs 45000 rupees.",
            }
        ],
        relevant_context_ids=["doc-1"],
        citation_ids=["doc-1"],
    )


def create_metrics(warning=True):
    metrics = {
        "precision_at_k": 1.0,
        "recall_at_k": 1.0,
        "reciprocal_rank": 1.0,
        "exact_match": 1.0,
        "citation_validity": 1.0,
        "semantic_similarity": 1.0,
        "faithfulness_score": 0.0,
        "faithfulness_details": {
            "faithfulness_score": 0.0,
            "supported_claims": 0,
            "contradicted_claims": 1,
            "unverifiable_claims": 0,
            "total_claims": 1,
            "claims": [
                {
                    "claim": (
                        "The laptop costs 35000 rupees."
                        if warning
                        else "The laptop costs 45000 rupees."
                    ),
                    "verdict": "contradicted",
                    "reason": "Mocked contradiction verdict.",
                }
            ],
            "numerical_audit": {
                "status": (
                    "numerical_discrepancy"
                    if warning
                    else "no_discrepancy_detected"
                ),
                "requires_review": warning,
                "original_values": ["45000"],
                "extracted_values": (
                    ["35000"] if warning else ["45000"]
                ),
                "missing_values": (
                    ["45000"] if warning else []
                ),
                "introduced_values": (
                    ["35000"] if warning else []
                ),
            },
        },
        "evaluation_errors": [],
    }

    metrics["faithfulness_reliability"] = (
        assess_faithfulness_reliability(
            metrics,
            requested=True,
        )
    )

    return metrics


def test_unreliable_score_excluded():
    result = diagnose_external_trace(
        create_trace(),
        create_metrics(),
    )

    assert result["faithfulness_used_for_diagnosis"] is False
    assert result["failure_type"] == "insufficient_evidence"


def test_unreliable_claim_excluded():
    result = diagnose_external_trace(
        create_trace(),
        create_metrics(),
    )

    assert result["finding_count"] == 0
    assert result["findings"] == []


def test_evaluator_review_reported():
    result = diagnose_external_trace(
        create_trace(),
        create_metrics(),
    )

    assert result["requires_evaluator_review"] is True

    assert (
        result["faithfulness_reliability_status"]
        == "requires_review"
    )


def test_provisional_score_used():
    trace = create_trace()
    trace.retrieved_contexts[0]["text"] = (
        "The laptop costs 35000 rupees."
    )

    result = diagnose_external_trace(
        trace,
        create_metrics(warning=False),
    )

    assert result["faithfulness_used_for_diagnosis"] is True
    assert result["failure_type"] == "generation_failure"
    assert result["findings"][0]["code"] == "contradicted_claim"


def test_retrieval_failure_preserved():
    trace = create_trace()
    trace.relevant_context_ids = ["missing-doc"]

    metrics = create_metrics()
    metrics["recall_at_k"] = 0.0
    metrics["reciprocal_rank"] = 0.0

    result = diagnose_external_trace(trace, metrics)

    assert result["failure_type"] == "retrieval_failure"

    assert any(
        finding["code"] == "missing_relevant_contexts"
        for finding in result["findings"]
    )


def test_citation_failure_preserved():
    trace = create_trace()
    trace.citation_ids = ["invalid-doc"]

    metrics = create_metrics()
    metrics["citation_validity"] = 0.0

    result = diagnose_external_trace(trace, metrics)

    assert any(
        finding["code"] == "invalid_citations"
        for finding in result["findings"]
    )


def test_reference_mismatch_preserved():
    trace = create_trace()
    trace.reference_answer = "The price is unavailable."

    metrics = create_metrics()
    metrics["exact_match"] = 0.0

    result = diagnose_external_trace(trace, metrics)

    assert any(
        finding["code"] == "reference_answer_mismatch"
        for finding in result["findings"]
    )


def test_independent_semantic_signal_preserved():
    metrics = create_metrics()
    metrics["semantic_similarity"] = 0.3

    result = diagnose_external_trace(
        create_trace(),
        metrics,
    )

    assert result["answer_status"] == "poor"
    assert result["faithfulness_used_for_diagnosis"] is False


@pytest.mark.parametrize(
    "status",
    [
        "not_evaluated",
        "insufficient_evidence",
        "evaluation_failed",
        "not_applicable",
        "requires_review",
    ],
)
def test_unusable_reliability_statuses(status):
    metrics = create_metrics()

    metrics["faithfulness_reliability"] = {
        "status": status,
        "raw_score": 0.0,
        "diagnostic_score": None,
        "usable_for_diagnosis": False,
        "requires_review": status in (
            "requires_review",
            "evaluation_failed",
        ),
    }

    result = diagnose_external_trace(
        create_trace(),
        metrics,
    )

    assert result["faithfulness_used_for_diagnosis"] is False
    assert result["finding_count"] == 0


def test_original_metrics_preserved():
    metrics = create_metrics()
    original = deepcopy(metrics)

    diagnose_external_trace(
        create_trace(),
        metrics,
    )

    assert metrics == original


def test_backward_compatibility():
    metrics = create_metrics(warning=False)
    del metrics["faithfulness_reliability"]

    result = diagnose_external_trace(
        create_trace(),
        metrics,
    )

    assert result["finding_count"] == 1

    assert result["findings"][0]["code"] == (
        "contradicted_claim"
    )
