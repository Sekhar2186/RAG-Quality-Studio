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


HEALTHY_METRICS = {
    "recall_at_k": 1.0,
    "reciprocal_rank": 1.0,
    "semantic_similarity": 0.9,
    "faithfulness_score": 1.0,
}


def get_codes(result):
    return [
        item["finding_code"]
        for item in result["recommendations"]
    ]


@pytest.mark.parametrize(
    "code, component, priority",
    [
        ("missing_relevant_contexts", "retrieval", "high"),
        ("invalid_citations", "citation", "high"),
        ("contradicted_claim", "generation", "high"),
        ("unsupported_claim", "generation", "medium"),
        ("reference_answer_mismatch", "answer_quality", "low"),
    ],
)
def test_finding_based_rules(code, component, priority):
    result = generate_improvement_plan(
        {
            "findings": [
                {
                    "code": code,
                    "evidence": {"example": "test evidence"},
                }
            ]
        },
        HEALTHY_METRICS,
    )

    assert result["recommendation_count"] == 1

    item = result["recommendations"][0]

    assert item["finding_code"] == code
    assert item["component"] == component
    assert item["priority"] == priority
    assert item["evidence_count"] == 1
    assert item["actions"]
    assert item["validation"]["procedure"]


def test_numerical_warning():
    result = generate_improvement_plan(
        {"findings": []},
        {
            "faithfulness_details": {
                "numerical_audit": {
                    "requires_review": True,
                    "missing_values": ["45000"],
                    "introduced_values": ["35000"],
                }
            }
        },
    )

    assert get_codes(result) == [
        "numerical_extraction_warning"
    ]

    assert result["requires_evaluator_review"] is True
    assert result["recommendations"][0]["component"] == (
        "evaluator"
    )


@pytest.mark.parametrize(
    "metric, value, code",
    [
        ("recall_at_k", 0.3, "low_retrieval_recall"),
        ("reciprocal_rank", 0.2, "poor_retrieval_ranking"),
        ("semantic_similarity", 0.6, "low_semantic_similarity"),
        ("faithfulness_score", 0.4, "low_faithfulness"),
    ],
)
def test_metric_based_rules(metric, value, code):
    result = generate_metric_recommendations(
        {**HEALTHY_METRICS, metric: value}
    )

    assert get_codes(result) == [code]

    assert result["recommendations"][0]["validation"][
        "current_value"
    ] == value


@pytest.mark.parametrize(
    "metric, value",
    [
        ("recall_at_k", 0.5),
        ("reciprocal_rank", 0.5),
        ("semantic_similarity", 0.75),
        ("faithfulness_score", 0.8),
    ],
)
def test_threshold_boundaries(metric, value):
    result = generate_metric_recommendations(
        {**HEALTHY_METRICS, metric: value}
    )

    assert result["recommendation_count"] == 0


@pytest.mark.parametrize(
    "value",
    [-0.1, 1.1, True, "0.5", float("nan")],
)
def test_invalid_metric_values(value):
    with pytest.raises(ValueError):
        generate_metric_recommendations(
            {"recall_at_k": value}
        )


def test_zero_is_evaluated_score():
    result = generate_metric_recommendations(
        {"recall_at_k": 0.0}
    )

    assert get_codes(result) == [
        "low_retrieval_recall"
    ]

    assert "recall_at_k" not in result[
        "unavailable_metrics"
    ]


def test_missing_metrics_are_not_failures():
    result = generate_metric_recommendations({})

    assert result["recommendation_count"] == 0
    assert len(result["unavailable_metrics"]) == 4


def test_healthy_unified_plan():
    result = generate_unified_improvement_plan(
        {"findings": []},
        HEALTHY_METRICS,
    )

    assert result["recommendation_count"] == 0
    assert result["requires_evaluator_review"] is False


def test_missing_evaluation_coverage():
    result = generate_unified_improvement_plan(
        {"findings": []},
        {},
    )

    assert get_codes(result) == [
        "evaluation_coverage_gap"
    ]

    assert len(result["unavailable_metrics"]) == 4


def test_evaluation_execution_error():
    result = generate_unified_improvement_plan(
        {"findings": []},
        {
            **HEALTHY_METRICS,
            "faithfulness_score": None,
            "evaluation_errors": [
                {
                    "metric": "faithfulness_score",
                    "reason": "Ollama unavailable",
                }
            ],
        },
    )

    assert get_codes(result) == [
        "evaluation_execution_error",
        "evaluation_coverage_gap",
    ]

    assert result["requires_evaluator_review"] is True


@pytest.mark.parametrize(
    "finding, metric, value, metric_code",
    [
        (
            "missing_relevant_contexts",
            "recall_at_k",
            0.3,
            "low_retrieval_recall",
        ),
        (
            "unsupported_claim",
            "faithfulness_score",
            0.4,
            "low_faithfulness",
        ),
        (
            "contradicted_claim",
            "faithfulness_score",
            0.4,
            "low_faithfulness",
        ),
        (
            "reference_answer_mismatch",
            "semantic_similarity",
            0.5,
            "low_semantic_similarity",
        ),
    ],
)
def test_recommendation_merging(
    finding, metric, value, metric_code
):
    result = generate_unified_improvement_plan(
        {
            "findings": [
                {
                    "code": finding,
                    "evidence": {"example": "test"},
                }
            ]
        },
        {**HEALTHY_METRICS, metric: value},
    )

    assert result["recommendation_count"] == 1

    item = result["recommendations"][0]

    assert item["source_codes"] == [
        finding,
        metric_code,
    ]

    assert item["evidence_count"] == 2
    assert len(item["validation_checks"]) == 2

    assert len(item["actions"]) == len(
        set(item["actions"])
    )


def test_priority_escalation():
    result = generate_unified_improvement_plan(
        {"findings": [{"code": "unsupported_claim"}]},
        {**HEALTHY_METRICS, "faithfulness_score": 0.3},
    )

    assert result["recommendations"][0]["priority"] == "high"


def test_repeated_findings_preserve_evidence():
    result = generate_unified_improvement_plan(
        {
            "findings": [
                {
                    "code": "unsupported_claim",
                    "evidence": {"claim": "Free meals."},
                },
                {
                    "code": "unsupported_claim",
                    "evidence": {"claim": "Free transport."},
                },
            ]
        },
        {**HEALTHY_METRICS, "faithfulness_score": 0.3},
    )

    assert result["recommendation_count"] == 1
    assert result["recommendations"][0]["evidence_count"] == 3


def test_unknown_finding():
    result = generate_unified_improvement_plan(
        {"findings": [{"code": "unknown_failure"}]},
        HEALTHY_METRICS,
    )

    assert result["unhandled_findings"] == [
        "unknown_failure"
    ]

    assert result["recommendation_count"] == 0


def test_custom_threshold():
    result = generate_unified_improvement_plan(
        {
            "findings": [],
            "thresholds": {"recall_at_k": 0.9},
        },
        {**HEALTHY_METRICS, "recall_at_k": 0.8},
    )

    assert get_codes(result) == [
        "low_retrieval_recall"
    ]


def test_numerical_warning_suppresses_metric_advice():
    result = generate_unified_improvement_plan(
        {"findings": []},
        {
            **HEALTHY_METRICS,
            "faithfulness_score": 0.4,
            "faithfulness_details": {
                "numerical_audit": {
                    "requires_review": True
                }
            },
        },
    )

    assert get_codes(result) == [
        "numerical_extraction_warning"
    ]

    assert result["requires_evaluator_review"] is True


def test_independent_retrieval_failure_is_preserved():
    result = generate_unified_improvement_plan(
        {"findings": []},
        {
            **HEALTHY_METRICS,
            "recall_at_k": 0.2,
            "faithfulness_score": 0.4,
            "faithfulness_details": {
                "numerical_audit": {
                    "requires_review": True
                }
            },
        },
    )

    assert get_codes(result) == [
        "low_retrieval_recall",
        "numerical_extraction_warning",
    ]


def test_claim_warning_requires_manual_verification():
    result = generate_unified_improvement_plan(
        {"findings": [{"code": "unsupported_claim"}]},
        {
            **HEALTHY_METRICS,
            "faithfulness_score": 0.4,
            "faithfulness_details": {
                "numerical_audit": {
                    "requires_review": True
                }
            },
        },
    )

    claim = next(
        item for item in result["recommendations"]
        if item["finding_code"] == "unsupported_claim"
    )

    assert claim["requires_manual_verification"] is True


def test_deterministic_output():
    diagnosis = {
        "findings": [
            {"code": "unsupported_claim"},
            {"code": "invalid_citations"},
        ]
    }

    metrics = {
        **HEALTHY_METRICS,
        "faithfulness_score": 0.3,
    }

    first = generate_unified_improvement_plan(
        diagnosis, metrics
    )

    second = generate_unified_improvement_plan(
        diagnosis, metrics
    )

    assert first == second


def test_input_data_is_not_modified():
    diagnosis = {
        "findings": [
            {
                "code": "unsupported_claim",
                "evidence": {"claim": "Free meals."},
            }
        ]
    }

    metrics = {
        **HEALTHY_METRICS,
        "faithfulness_score": 0.3,
    }

    original_diagnosis = deepcopy(diagnosis)
    original_metrics = deepcopy(metrics)

    generate_unified_improvement_plan(
        diagnosis, metrics
    )

    assert diagnosis == original_diagnosis
    assert metrics == original_metrics


def test_output_mutation_does_not_change_rules():
    diagnosis = {
        "findings": [{"code": "unsupported_claim"}]
    }

    first = generate_unified_improvement_plan(
        diagnosis,
        HEALTHY_METRICS,
    )

    first["recommendations"][0]["actions"].clear()

    second = generate_unified_improvement_plan(
        diagnosis,
        HEALTHY_METRICS,
    )

    assert second["recommendations"][0]["actions"]
