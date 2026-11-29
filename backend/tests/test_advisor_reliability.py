
from copy import deepcopy

import pytest

from app.services.improvement_advisor_service import (
    generate_improvement_plan,
)

from app.services.metric_advisor_service import (
    generate_metric_recommendations,
)

from app.services.unified_advisor_service import (
    generate_unified_improvement_plan,
)


def create_metrics(
    status="requires_review",
    usable=False,
    review=True,
    numerical_warning=False,
):
    return {
        "recall_at_k": 1.0,
        "reciprocal_rank": 1.0,
        "semantic_similarity": 1.0,
        "faithfulness_score": 0.0,
        "citation_validity": 1.0,
        "exact_match": 1.0,
        "faithfulness_details": {
            "contradicted_claims": 1,
            "supported_claims": 0,
            "unverifiable_claims": 0,
            "total_claims": 1,
            "numerical_audit": {
                "status": (
                    "numerical_discrepancy"
                    if numerical_warning
                    else "no_discrepancy_detected"
                ),
                "requires_review": numerical_warning,
            },
        },
        "faithfulness_reliability": {
            "status": status,
            "reason": "Controlled reliability test.",
            "raw_score": 0.0,
            "diagnostic_score": 0.0 if usable else None,
            "usable_for_diagnosis": usable,
            "requires_review": review,
        },
        "evaluation_errors": [],
    }


def create_diagnosis(*codes):
    return {
        "failure_type": "insufficient_evidence",
        "findings": [
            {
                "code": code,
                "evidence": {
                    "claim": "Controlled test claim",
                },
            }
            for code in codes
        ],
    }


def recommendation_codes(plan):
    return {
        item["finding_code"]
        for item in plan["recommendations"]
    }


def test_unreliable_unsupported_claim_excluded():
    plan = generate_improvement_plan(
        create_diagnosis("unsupported_claim"),
        create_metrics(),
    )

    assert "unsupported_claim" not in recommendation_codes(plan)
    assert plan["requires_evaluator_review"] is True


def test_unreliable_contradicted_claim_excluded():
    plan = generate_improvement_plan(
        create_diagnosis("contradicted_claim"),
        create_metrics(),
    )

    assert "contradicted_claim" not in recommendation_codes(plan)


def test_unreliable_metric_excluded():
    plan = generate_metric_recommendations(
        create_metrics()
    )

    assert "low_faithfulness" not in recommendation_codes(plan)
    assert "faithfulness_score" in plan["unavailable_metrics"]


def test_evaluator_review_recommendation():
    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        create_metrics(),
    )

    assert (
        "faithfulness_reliability_review"
        in recommendation_codes(plan)
    )

    assert plan["requires_evaluator_review"] is True


def test_evaluator_review_component():
    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        create_metrics(),
    )

    recommendation = next(
        item
        for item in plan["recommendations"]
        if item["finding_code"]
        == "faithfulness_reliability_review"
    )

    assert recommendation["component"] == "evaluator"
    assert recommendation["priority"] == "high"


def test_numerical_warning_preserved():
    metrics = create_metrics(
        numerical_warning=True
    )

    plan = generate_unified_improvement_plan(
        create_diagnosis("contradicted_claim"),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "numerical_extraction_warning" in codes
    assert "contradicted_claim" not in codes
    assert "low_faithfulness" not in codes


def test_duplicate_review_avoided():
    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        create_metrics(numerical_warning=True),
    )

    codes = recommendation_codes(plan)

    assert "numerical_extraction_warning" in codes
    assert "faithfulness_reliability_review" not in codes


def test_execution_error_preserved():
    metrics = create_metrics(
        status="evaluation_failed"
    )

    metrics["evaluation_errors"] = [
        {
            "metric": "faithfulness_score",
            "reason": "Ollama evaluation failed",
        }
    ]

    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "evaluation_execution_error" in codes
    assert "faithfulness_reliability_review" not in codes
    assert "low_faithfulness" not in codes


def test_retrieval_recommendation_preserved():
    metrics = create_metrics()

    metrics["recall_at_k"] = 0.2

    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        metrics,
    )

    assert (
        "low_retrieval_recall"
        in recommendation_codes(plan)
    )


def test_citation_recommendation_preserved():
    metrics = create_metrics()
    metrics["citation_validity"] = 0.0

    plan = generate_unified_improvement_plan(
        create_diagnosis("invalid_citations"),
        metrics,
    )

    assert (
        "invalid_citations"
        in recommendation_codes(plan)
    )


def test_semantic_recommendation_preserved():
    metrics = create_metrics()

    metrics["semantic_similarity"] = 0.3

    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        metrics,
    )

    assert (
        "low_semantic_similarity"
        in recommendation_codes(plan)
    )


def test_reference_mismatch_preserved():
    metrics = create_metrics()
    metrics["exact_match"] = 0.0

    plan = generate_unified_improvement_plan(
        create_diagnosis("reference_answer_mismatch"),
        metrics,
    )

    assert (
        "reference_answer_mismatch"
        in recommendation_codes(plan)
    )


def test_provisional_faithfulness_used():
    metrics = create_metrics(
        status="provisional",
        usable=True,
        review=False,
    )

    plan = generate_metric_recommendations(metrics)

    assert "low_faithfulness" in recommendation_codes(plan)
    assert plan["requires_evaluator_review"] is False


def test_diagnostic_score_used_instead_of_raw_score():
    metrics = create_metrics(
        status="provisional",
        usable=True,
        review=False,
    )

    metrics["faithfulness_score"] = 0.9

    metrics["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.3

    plan = generate_metric_recommendations(metrics)

    recommendation = next(
        item
        for item in plan["recommendations"]
        if item["finding_code"] == "low_faithfulness"
    )

    assert (
        recommendation["validation"]["current_value"]
        == 0.3
    )


def test_healthy_diagnostic_score_prevents_false_warning():
    metrics = create_metrics(
        status="provisional",
        usable=True,
        review=False,
    )

    metrics["faithfulness_score"] = 0.1

    metrics["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.95

    plan = generate_metric_recommendations(metrics)

    assert "low_faithfulness" not in recommendation_codes(plan)


def test_provisional_claim_recommendation_preserved():
    metrics = create_metrics(
        status="provisional",
        usable=True,
        review=False,
    )

    plan = generate_unified_improvement_plan(
        create_diagnosis("contradicted_claim"),
        metrics,
    )

    assert "contradicted_claim" in recommendation_codes(plan)


@pytest.mark.parametrize(
    "status",
    [
        "not_evaluated",
        "not_applicable",
        "insufficient_evidence",
        "evaluation_failed",
        "requires_review",
    ],
)
def test_unusable_statuses_exclude_grounding_actions(status):
    metrics = create_metrics(
        status=status,
        usable=False,
        review=status in (
            "evaluation_failed",
            "requires_review",
        ),
    )

    plan = generate_unified_improvement_plan(
        create_diagnosis(
            "contradicted_claim",
            "unsupported_claim",
        ),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "contradicted_claim" not in codes
    assert "unsupported_claim" not in codes
    assert "low_faithfulness" not in codes

    assert "faithfulness_score" in plan["unavailable_metrics"]


def test_missing_evidence_not_treated_as_failure():
    metrics = create_metrics(
        status="insufficient_evidence",
        usable=False,
        review=False,
    )

    plan = generate_unified_improvement_plan(
        create_diagnosis(),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "evaluation_coverage_gap" in codes
    assert "faithfulness_reliability_review" not in codes
    assert "low_faithfulness" not in codes


def test_original_metrics_not_modified():
    metrics = create_metrics()

    original = deepcopy(metrics)

    generate_unified_improvement_plan(
        create_diagnosis("unsupported_claim"),
        metrics,
    )

    assert metrics == original


def test_original_diagnosis_not_modified():
    diagnosis = create_diagnosis(
        "contradicted_claim",
        "invalid_citations",
    )

    original = deepcopy(diagnosis)

    generate_unified_improvement_plan(
        diagnosis,
        create_metrics(),
    )

    assert diagnosis == original


def test_legacy_compatibility():
    metrics = create_metrics()

    del metrics["faithfulness_reliability"]

    plan = generate_unified_improvement_plan(
        create_diagnosis("contradicted_claim"),
        metrics,
    )

    assert "contradicted_claim" in recommendation_codes(plan)


def test_deterministic_recommendations():
    metrics = create_metrics()
    diagnosis = create_diagnosis("invalid_citations")

    first = generate_unified_improvement_plan(
        diagnosis,
        metrics,
    )

    second = generate_unified_improvement_plan(
        diagnosis,
        metrics,
    )

    assert first == second
