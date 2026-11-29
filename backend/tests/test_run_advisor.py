
from copy import deepcopy

import pytest

from app.services.run_advisor_service import (
    generate_run_improvement_plan,
    normalize_action,
    unique_actions,
)


def recommendation(
    code="unsupported_claim",
    component="generation",
    priority="medium",
    **overrides,
):

    result = {
        "finding_code": code,
        "source_codes": [code],
        "component": component,
        "priority": priority,
        "title": code,
        "actions": ["Review the affected response."],
        "evidence": [{"example": code}],
        "validation": {
            "metric": "manual_review",
            "current_value": None,
            "target": None,
            "procedure": "Verify and re-evaluate.",
        },
    }

    result.update(overrides)

    return result


def trace(
    trace_id,
    recommendations=None,
    review=False,
    unavailable=None,
    unhandled=None,
    failure_type="generation_failure",
):

    return {
        "trace_id": trace_id,
        "question": f"Question {trace_id}",
        "improvement_plan": {
            "failure_type": failure_type,
            "recommendations": (
                recommendations
                if recommendations is not None
                else []
            ),
            "requires_evaluator_review": review,
            "unavailable_metrics": unavailable or [],
            "unhandled_findings": unhandled or [],
        },
    }


def find_group(plan, group_code):

    for section in (
        "rag_improvements",
        "evaluator_improvements",
        "evaluation_improvements",
    ):

        for group in plan[section]:

            if group["group_code"] == group_code:

                return group

    raise AssertionError(
        f"Group not found: {group_code}"
    )


def test_empty_run():

    plan = generate_run_improvement_plan([])

    assert plan["total_trace_count"] == 0
    assert plan["advised_trace_count"] == 0
    assert plan["advice_coverage"] is None
    assert plan["unique_improvement_count"] == 0
    assert plan["rag_improvements"] == []
    assert plan["evaluator_improvements"] == []
    assert plan["evaluation_improvements"] == []


def test_single_recommendation():

    plan = generate_run_improvement_plan([
        trace(1, [recommendation()])
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["affected_trace_count"] == 1
    assert group["affected_trace_rate"] == 1.0
    assert group["affected_trace_ids"] == [1]
    assert plan["unique_improvement_count"] == 1


def test_healthy_trace_without_recommendations():

    plan = generate_run_improvement_plan([
        trace(
            1,
            failure_type="no_detected_failure",
        )
    ])

    assert plan["advised_trace_count"] == 1
    assert plan["affected_trace_count"] == 0
    assert plan["unaffected_advised_trace_count"] == 1
    assert plan["unique_improvement_count"] == 0


def test_missing_plan_not_counted_as_healthy():

    plan = generate_run_improvement_plan([
        {"trace_id": 1},
        trace(2),
    ])

    assert plan["missing_plan_count"] == 1
    assert plan["advised_trace_count"] == 1
    assert plan["unaffected_advised_trace_count"] == 1
    assert plan["advice_coverage"] == 0.5


def test_all_plans_missing():

    plan = generate_run_improvement_plan([
        {"trace_id": 1},
        {"trace_id": 2},
    ])

    assert plan["advice_coverage"] == 0.0
    assert plan["missing_plan_count"] == 2
    assert plan["unaffected_advised_trace_count"] == 0


def test_related_grounding_codes_grouped():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation("unsupported_claim")
        ]),
        trace(2, [
            recommendation("low_faithfulness")
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert plan["unique_improvement_count"] == 1

    assert group["affected_trace_count"] == 2

    assert set(group["source_codes"]) == {
        "unsupported_claim",
        "low_faithfulness",
    }


def test_related_retrieval_codes_grouped():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                "missing_relevant_contexts",
                "retrieval",
            )
        ]),
        trace(2, [
            recommendation(
                "low_retrieval_recall",
                "retrieval",
            )
        ]),
    ])

    group = find_group(
        plan,
        "retrieval_coverage",
    )

    assert group["affected_trace_count"] == 2
    assert plan["unique_improvement_count"] == 1


def test_related_answer_quality_codes_grouped():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                "reference_answer_mismatch",
                "answer_quality",
            )
        ]),
        trace(2, [
            recommendation(
                "low_semantic_similarity",
                "answer_quality",
            )
        ]),
    ])

    group = find_group(
        plan,
        "answer_relevance",
    )

    assert group["affected_trace_count"] == 2
    assert plan["unique_improvement_count"] == 1


def test_contradicted_claims_remain_separate():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation("unsupported_claim"),
            recommendation("contradicted_claim"),
        ])
    ])

    assert plan["unique_improvement_count"] == 2

    assert find_group(
        plan,
        "contradicted_claims",
    )["affected_trace_count"] == 1


def test_duplicate_recommendations_do_not_inflate_frequency():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation("unsupported_claim"),
            recommendation("low_faithfulness"),
            recommendation("unsupported_claim"),
        ])
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["affected_trace_count"] == 1
    assert group["affected_trace_rate"] == 1.0
    assert group["recommendation_count"] == 3


def test_overlapping_groups_count_unique_traces():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(),
            recommendation(
                "invalid_citations",
                "citation",
            ),
        ])
    ])

    assert plan["affected_trace_count"] == 1
    assert plan["rag_affected_trace_count"] == 1
    assert plan["unique_improvement_count"] == 2


def test_priority_escalation():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(priority="low")
        ]),
        trace(2, [
            recommendation(priority="high")
        ]),
        trace(3, [
            recommendation(priority="medium")
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["priority"] == "high"
    assert plan["priority_counts"]["high"] == 1


def test_priority_before_frequency():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(priority="medium"),
            recommendation(
                "invalid_citations",
                "citation",
                "high",
            ),
        ]),
        trace(2, [
            recommendation(priority="medium")
        ]),
    ])

    assert plan["rag_improvements"][0][
        "group_code"
    ] == "citation_validation"


def test_frequency_order_with_equal_priority():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(priority="high"),
            recommendation(
                "invalid_citations",
                "citation",
                "high",
            ),
        ]),
        trace(2, [
            recommendation(priority="high")
        ]),
    ])

    assert plan["rag_improvements"][0][
        "group_code"
    ] == "evidence_grounding"


def test_alphabetical_tie_breaker():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(priority="high"),
            recommendation(
                "invalid_citations",
                "citation",
                "high",
            ),
        ])
    ])

    codes = [
        item["group_code"]
        for item in plan["rag_improvements"]
    ]

    assert codes == [
        "citation_validation",
        "evidence_grounding",
    ]


def test_evaluator_improvements_separated():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(),
            recommendation(
                "numerical_extraction_warning",
                "evaluator",
                "high",
            ),
        ], review=True)
    ])

    assert len(plan["rag_improvements"]) == 1
    assert len(plan["evaluator_improvements"]) == 1

    assert plan["rag_affected_trace_count"] == 1
    assert plan["evaluator_affected_trace_count"] == 1

    assert plan["affected_trace_count"] == 1


def test_evaluation_coverage_separated():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                "evaluation_coverage_gap",
                "evaluation",
            )
        ])
    ])

    assert plan["rag_improvements"] == []
    assert len(plan["evaluation_improvements"]) == 1

    assert plan["evaluation_affected_trace_count"] == 1


def test_review_flag_preserved_without_recommendations():

    plan = generate_run_improvement_plan([
        trace(1, review=True)
    ])

    assert plan["requires_evaluator_review"] is True
    assert plan["evaluator_review_trace_count"] == 1
    assert plan["evaluator_review_trace_ids"] == [1]


def test_evaluator_review_counts_unique_traces():

    plan = generate_run_improvement_plan([
        trace(3, review=True),
        trace(1, review=True),
        trace(2, review=False),
    ])

    assert plan["evaluator_review_trace_count"] == 2
    assert plan["evaluator_review_trace_ids"] == [1, 3]


def test_action_normalization():

    assert normalize_action(
        "  REVIEW   the answer. "
    ) == "review the answer"


def test_known_semantic_action_alias():

    actions = unique_actions([
        "Compare the generated and reference answers.",
        "Compare generated and reference answers.",
    ])

    assert len(actions) == 1


def test_action_deduplication_across_traces():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                actions=["Review the answer."]
            )
        ]),
        trace(2, [
            recommendation(
                actions=["REVIEW THE ANSWER!"]
            )
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["actions"] == [
        "Review the answer."
    ]


def test_distinct_actions_preserved():

    actions = unique_actions([
        "Review retrieval.",
        "Review generation.",
        "Review retrieval.",
    ])

    assert actions == [
        "Review retrieval.",
        "Review generation.",
    ]


def test_evidence_traceability():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                evidence=[{"claim": "Claim A"}]
            )
        ]),
        trace(2, [
            recommendation(
                evidence=[{"claim": "Claim B"}]
            )
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["evidence_count"] == 2

    evidence = {
        item["trace_id"]: item
        for item in group["evidence"]
    }

    assert evidence[1]["question"] == "Question 1"

    assert evidence[1]["evidence"] == {
        "claim": "Claim A"
    }

    assert evidence[2]["evidence"] == {
        "claim": "Claim B"
    }


def test_identical_evidence_across_traces_preserved():

    plan = generate_run_improvement_plan([
        trace(1, [recommendation()]),
        trace(2, [recommendation()]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["evidence_count"] == 2


def test_duplicate_evidence_within_trace_removed():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                evidence=[
                    {"claim": "Same claim"},
                    {"claim": "Same claim"},
                ]
            )
        ])
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["evidence_count"] == 1


def test_validation_values_remain_trace_specific():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                validation={
                    "metric": "faithfulness_score",
                    "current_value": 0.2,
                    "target": 1,
                    "procedure": "Re-evaluate.",
                }
            )
        ]),
        trace(2, [
            recommendation(
                validation={
                    "metric": "faithfulness_score",
                    "current_value": 0.7,
                    "target": 1,
                    "procedure": "Re-evaluate.",
                }
            )
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    values = {
        item["trace_id"]: item["current_value"]
        for item in group["validation_checks"]
    }

    assert values == {
        1: 0.2,
        2: 0.7,
    }


def test_multiple_validation_checks_preserved():

    checks = [
        {
            "metric": "faithfulness_score",
            "current_value": 0.5,
            "target": 1,
        },
        {
            "metric": "manual_review",
            "current_value": None,
            "target": None,
        },
    ]

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                validation_checks=checks
            )
        ])
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["validation_check_count"] == 2


def test_suggested_prompts_deduplicated():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                suggested_prompt="Use evidence only."
            )
        ]),
        trace(2, [
            recommendation(
                suggested_prompt="Use evidence only."
            )
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["suggested_prompts"] == [
        "Use evidence only."
    ]


def test_manual_verification_flag_preserved():

    plan = generate_run_improvement_plan([
        trace(1, [recommendation()]),
        trace(2, [
            recommendation(
                requires_manual_verification=True
            )
        ]),
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["requires_manual_verification"] is True


def test_unavailable_metric_counts():

    plan = generate_run_improvement_plan([
        trace(
            1,
            unavailable=[
                "faithfulness_score",
                "faithfulness_score",
                "recall_at_k",
            ],
        ),
        trace(
            2,
            unavailable=["faithfulness_score"],
        ),
    ])

    assert plan["unavailable_metric_counts"] == {
        "faithfulness_score": 2,
        "recall_at_k": 1,
    }


def test_unhandled_finding_counts():

    plan = generate_run_improvement_plan([
        trace(
            1,
            unhandled=["unknown", "unknown"],
        ),
        trace(
            2,
            unhandled=["unknown"],
        ),
    ])

    assert plan["unhandled_finding_counts"] == {
        "unknown": 2
    }


def test_failure_type_counts():

    plan = generate_run_improvement_plan([
        trace(1, failure_type="generation_failure"),
        trace(2, failure_type="generation_failure"),
        trace(3, failure_type="retrieval_failure"),
        trace(4, failure_type="insufficient_evidence"),
    ])

    assert plan["failure_types"] == {
        "generation_failure": 2,
        "retrieval_failure": 1,
        "insufficient_evidence": 1,
    }


def test_affected_rates_with_missing_plans():

    plan = generate_run_improvement_plan([
        trace(1, [recommendation()]),
        trace(2),
        {"trace_id": 3},
        {"trace_id": 4},
    ])

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert group["affected_trace_rate"] == 0.25
    assert group["advised_trace_rate"] == 0.5
    assert plan["advice_coverage"] == 0.5


def test_unknown_recommendation_preserved():

    plan = generate_run_improvement_plan([
        trace(1, [
            recommendation(
                code="custom_future_finding",
                component="retrieval",
            )
        ])
    ])

    group = find_group(
        plan,
        "custom_future_finding",
    )

    assert group["source_codes"] == [
        "custom_future_finding"
    ]


def test_duplicate_trace_ids_rejected():

    with pytest.raises(
        ValueError,
        match="Duplicate trace ID",
    ):

        generate_run_improvement_plan([
            trace(1),
            trace(1),
        ])


@pytest.mark.parametrize(
    "invalid_id",
    [None, 0, -1, True, "1", 1.5],
)
def test_invalid_trace_ids_rejected(invalid_id):

    with pytest.raises(
        ValueError,
        match="positive integer trace ID",
    ):

        generate_run_improvement_plan([
            trace(invalid_id)
        ])


@pytest.mark.parametrize(
    "invalid_results",
    [None, {}, "invalid", 123],
)
def test_invalid_results_rejected(invalid_results):

    with pytest.raises(
        ValueError,
        match="Results must be a list",
    ):

        generate_run_improvement_plan(
            invalid_results
        )


def test_input_data_not_modified():

    results = [
        trace(1, [recommendation()]),
        trace(2, [recommendation()]),
    ]

    original = deepcopy(results)

    generate_run_improvement_plan(results)

    assert results == original


def test_deterministic_output():

    results = [
        trace(1, [recommendation()]),
        trace(2, [recommendation()]),
    ]

    first = generate_run_improvement_plan(results)

    second = generate_run_improvement_plan(results)

    assert first == second


def test_output_does_not_share_mutable_evidence():

    results = [
        trace(1, [recommendation()])
    ]

    original = deepcopy(results)

    plan = generate_run_improvement_plan(results)

    group = find_group(
        plan,
        "evidence_grounding",
    )

    group["evidence"][0]["evidence"][
        "example"
    ] = "modified"

    assert results == original


def test_large_run_aggregation():

    results = [
        trace(
            trace_id,
            [
                recommendation(
                    priority="high"
                )
            ],
        )
        for trace_id in range(1, 1001)
    ]

    plan = generate_run_improvement_plan(results)

    group = find_group(
        plan,
        "evidence_grounding",
    )

    assert plan["total_trace_count"] == 1000
    assert plan["advised_trace_count"] == 1000
    assert plan["unique_improvement_count"] == 1
    assert group["affected_trace_count"] == 1000
    assert group["affected_trace_rate"] == 1.0
    assert group["evidence_count"] == 1000
    assert len(group["actions"]) == 1
    assert plan["advice_coverage"] == 1.0
