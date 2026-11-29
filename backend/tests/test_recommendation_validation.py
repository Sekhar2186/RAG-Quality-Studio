
from copy import deepcopy

import pytest

from app.services.recommendation_validation_service import (
    VALIDATION_STATUSES,
    classify_target_outcome,
    extract_validation_targets,
    validate_run_recommendations,
    is_valid_validation_value,
    build_pair_index,
    build_result_index,
)


def make_check(
    metric="recall_at_k",
    current=0.4,
    target=1.0,
    trace_id=1,
):

    return {
        "trace_id": trace_id,
        "metric": metric,
        "current_value": current,
        "target": target,
        "procedure": "Re-evaluate the original question.",
    }


def make_group(
    checks,
    code="retrieval_coverage",
    manual=False,
):

    return {
        "group_code": code,
        "validation_checks": checks,
        "requires_manual_verification": manual,
    }


def make_plan(*checks, manual=False):

    return {
        "rag_improvements": [
            make_group(
                list(checks),
                manual=manual,
            )
        ],
        "evaluator_improvements": [],
        "evaluation_improvements": [],
    }


def make_pair(
    metric="recall_at_k",
    before=0.4,
    after=1.0,
    comparable=True,
    baseline_id=1,
    optimized_id=101,
):

    return {
        "baseline_trace_id": baseline_id,
        "optimized_trace_id": optimized_id,
        "metric_comparisons": {
            metric: {
                "comparable": comparable,
                "baseline_value": before,
                "optimized_value": after,
                "exclusion_reasons": (
                    []
                    if comparable
                    else ["metric_evidence_unavailable"]
                ),
            },
        },
    }


def validate_one(
    metric="recall_at_k",
    before=0.4,
    after=1.0,
    target=1.0,
    comparable=True,
    manual=False,
):

    report = validate_run_recommendations(
        make_plan(
            make_check(
                metric,
                before,
                target,
            ),
            manual=manual,
        ),
        [
            make_pair(
                metric,
                before,
                after,
                comparable,
            )
        ],
    )

    return report["validations"][0]


def make_claim_result(trace_id, verdicts):

    supported = verdicts.count("supported")

    contradicted = verdicts.count("contradicted")

    unsupported = verdicts.count(
        "not_enough_information"
    )

    score = round(
        supported / len(verdicts),
        4,
    )

    claims = [
        {
            "claim": f"Claim {index}",
            "verdict": verdict,
            "reason": "Synthetic evidence",
        }

        for index, verdict in enumerate(
            verdicts,
            start=1,
        )
    ]

    findings = []

    for claim in claims:

        if claim["verdict"] == "contradicted":

            findings.append({
                "code": "contradicted_claim",
                "evidence": {
                    "claim": claim["claim"],
                },
            })

        elif (
            claim["verdict"]
            == "not_enough_information"
        ):

            findings.append({
                "code": "unsupported_claim",
                "evidence": {
                    "claim": claim["claim"],
                },
            })

    return {
        "trace_id": trace_id,

        "metrics": {
            "faithfulness_score": score,
        },

        "faithfulness_reliability": {
            "status": "provisional",
            "raw_score": score,
            "diagnostic_score": score,
            "usable_for_diagnosis": True,
            "requires_review": False,
        },

        "faithfulness_details": {
            "faithfulness_score": score,
            "total_claims": len(verdicts),
            "supported_claims": supported,
            "contradicted_claims": contradicted,
            "unverifiable_claims": unsupported,
            "claims": claims,
            "numerical_audit": {
                "status": "no_discrepancy_detected",
                "requires_review": False,
            },
        },

        "diagnosis": {
            "faithfulness_used_for_diagnosis": True,
            "requires_evaluator_review": False,
            "findings": findings,
        },
    }


def make_claim_inputs(
    before_count=1,
    after_count=0,
):

    before = make_claim_result(
        1,
        ["supported"]
        + ["contradicted"] * before_count,
    )

    after = make_claim_result(
        101,
        ["supported"]
        + ["contradicted"] * after_count,
    )

    pair = make_pair(
        "faithfulness_score",
        before["metrics"]["faithfulness_score"],
        after["metrics"]["faithfulness_score"],
    )

    transition = {
        (True, True): "persistent",
        (True, False): "resolved",
        (False, True): "newly_introduced",
        (False, False): "no_detected_failure",
    }[
        (
            before_count > 0,
            after_count > 0,
        )
    ]

    resolution = {
        "baseline_trace_id": 1,
        "optimized_trace_id": 101,
        "transitions": {
            "contradicted_claim": {
                "status": transition,
            },
        },
    }

    plan = make_plan(
        make_check(
            "contradicted_claims",
            before_count,
            0,
        )
    )

    return plan, pair, resolution, before, after


def validate_claim_inputs(inputs):

    plan, pair, resolution, before, after = inputs

    report = validate_run_recommendations(
        baseline_plan=plan,
        pair_comparisons=[pair],
        failure_resolutions=[resolution],
        baseline_results=[before],
        optimized_results=[after],
    )

    return report["validations"][0]


@pytest.mark.parametrize(
    "before,after,target,expected",
    [
        (0.4, 1.0, 1.0, "target_achieved"),
        (0.4, 0.8, 1.0, "partially_achieved"),
        (0.4, 0.4, 1.0, "no_improvement"),
        (0.4, 0.2, 1.0, "regressed"),
        (1.0, 1.0, 1.0, "already_satisfied"),
        (1.0, 0.8, 1.0, "regressed"),
        (0.8, 0.9, 0.75, "already_satisfied"),
        (0.9, 0.8, 0.75, "already_satisfied"),
        (0.7, 0.75, 0.75, "target_achieved"),
        (0.7, 0.9, 0.75, "target_achieved"),
        (0.0, 1.0, 1.0, "target_achieved"),
        (0.0, 0.0, 1.0, "no_improvement"),
    ],
)
def test_higher_is_better(
    before,
    after,
    target,
    expected,
):

    assert classify_target_outcome(
        before,
        after,
        target,
        "higher_is_better",
    ) == expected


@pytest.mark.parametrize(
    "before,after,target,expected",
    [
        (3, 0, 0, "target_achieved"),
        (3, 1, 0, "partially_achieved"),
        (3, 3, 0, "no_improvement"),
        (3, 4, 0, "regressed"),
        (0, 0, 0, "already_satisfied"),
        (0, 1, 0, "regressed"),
        (5, 2, 2, "target_achieved"),
        (2, 1, 2, "already_satisfied"),
        (1, 2, 2, "already_satisfied"),
        (1, 3, 2, "regressed"),
    ],
)
def test_lower_is_better(
    before,
    after,
    target,
    expected,
):

    assert classify_target_outcome(
        before,
        after,
        target,
        "lower_is_better",
    ) == expected


@pytest.mark.parametrize(
    "direction",
    ["manual", None, "unknown"],
)
def test_invalid_direction(direction):

    with pytest.raises(ValueError):

        classify_target_outcome(
            0.4,
            1.0,
            1.0,
            direction,
        )


@pytest.mark.parametrize(
    "metric",
    [
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "exact_match",
        "citation_validity",
        "semantic_similarity",
        "faithfulness_score",
    ],
)
def test_quality_metric_targets(metric):

    result = validate_one(metric=metric)

    assert result["status"] == "target_achieved"

    assert result["automatically_validated"] is True

    assert result["baseline_target_satisfied"] is False

    assert result["optimized_target_satisfied"] is True

    assert result["absolute_change"] == 0.6

    assert result["action_implementation_verified"] is False


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        -0.1,
        1.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        "0.5",
        [],
        {},
    ],
)
def test_invalid_quality_values(value):

    assert not is_valid_validation_value(
        "recall_at_k",
        value,
    )


@pytest.mark.parametrize(
    "value",
    [0, 0.5, 1, 1.0],
)
def test_valid_quality_values(value):

    assert is_valid_validation_value(
        "recall_at_k",
        value,
    )


@pytest.mark.parametrize(
    "metric",
    [
        "contradicted_claims",
        "evaluation_error_count",
    ],
)
@pytest.mark.parametrize(
    "value",
    [0, 1, 5],
)
def test_valid_counts(metric, value):

    assert is_valid_validation_value(
        metric,
        value,
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        -1,
        1.0,
        0.5,
        "1",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_counts(value):

    assert not is_valid_validation_value(
        "contradicted_claims",
        value,
    )


@pytest.mark.parametrize(
    "metric",
    [
        "manual_answer_review",
        "manual_extraction_review",
        "manual_evaluator_review",
        "evaluation_coverage",
    ],
)
def test_manual_targets(metric):

    result = validate_one(
        metric=metric,
        before=None,
        after=None,
        target=None,
    )

    assert result["status"] == "manual_review_required"

    assert result["automatically_validated"] is False

    assert result["requires_manual_verification"] is True

    assert result["optimized_target_satisfied"] is None


def test_advisor_manual_verification():

    result = validate_one(manual=True)

    assert result["status"] == "manual_review_required"

    assert (
        "advisor_requires_manual_verification"
        in result["exclusion_reasons"]
    )


def test_execution_errors_require_manual_review():

    result = validate_one(
        metric="evaluation_error_count",
        before=3,
        after=0,
        target=0,
    )

    assert result["status"] == "manual_review_required"

    assert result["automatically_validated"] is False

    assert (
        "evaluation_execution_coverage_requires_verification"
        in result["exclusion_reasons"]
    )


def test_unreliable_metric_excluded():

    result = validate_one(
        metric="faithfulness_score",
        comparable=False,
    )

    assert result["status"] == "indeterminate"

    assert result["baseline_value"] is None

    assert result["optimized_value"] is None

    assert result["automatically_validated"] is False

    assert (
        "metric_evidence_unavailable"
        in result["exclusion_reasons"]
    )


def test_unmatched_baseline():

    report = validate_run_recommendations(
        make_plan(make_check()),
        [],
    )

    result = report["validations"][0]

    assert result["status"] == "indeterminate"

    assert result["optimized_trace_id"] is None

    assert (
        "baseline_trace_not_matched"
        in result["exclusion_reasons"]
    )


def test_missing_metric_comparison():

    report = validate_run_recommendations(
        make_plan(make_check()),
        [make_pair(metric="citation_validity")],
    )

    assert (
        report["validations"][0]["status"]
        == "indeterminate"
    )


@pytest.mark.parametrize(
    "value",
    [None, True, -1, 1.5, float("nan")],
)
def test_invalid_optimized_value(value):

    result = validate_one(after=value)

    assert result["status"] == "indeterminate"

    assert result["automatically_validated"] is False


def test_original_baseline_mismatch():

    report = validate_run_recommendations(
        make_plan(make_check(current=0.3)),
        [make_pair(before=0.4)],
    )

    result = report["validations"][0]

    assert result["status"] == "indeterminate"

    assert (
        "original_baseline_value_mismatch"
        in result["exclusion_reasons"]
    )


@pytest.mark.parametrize(
    "value",
    [None, True, -1, 1.5, "0.4"],
)
def test_invalid_original_baseline(value):

    report = validate_run_recommendations(
        make_plan(make_check(current=value)),
        [make_pair()],
    )

    assert (
        report["validations"][0]["status"]
        == "indeterminate"
    )


def test_duplicate_targets_removed():

    plan = make_plan(
        make_check(),
        make_check(),
        make_check(),
    )

    report = validate_run_recommendations(
        plan,
        [make_pair()],
    )

    assert report["source_validation_check_count"] == 3

    assert report["unique_validation_target_count"] == 1

    assert report["duplicate_validation_check_count"] == 2

    assert report["validations"][0]["source_check_count"] == 3


def test_duplicate_targets_across_groups():

    plan = {
        "rag_improvements": [
            make_group(
                [make_check()],
                code="group_a",
            ),
            make_group(
                [make_check()],
                code="group_b",
            ),
        ],
    }

    report = validate_run_recommendations(
        plan,
        [make_pair()],
    )

    assert report["unique_validation_target_count"] == 1

    assert len(report["group_summaries"]) == 2

    assert set(
        report["validations"][0]["group_codes"]
    ) == {"group_a", "group_b"}


def test_distinct_targets_preserved():

    plan = make_plan(
        make_check(target=0.75),
        make_check(target=1.0),
    )

    report = validate_run_recommendations(
        plan,
        [make_pair(after=0.8)],
    )

    assert report["unique_validation_target_count"] == 2

    assert {
        item["status"]
        for item in report["validations"]
    } == {
        "target_achieved",
        "partially_achieved",
    }


def test_distinct_traces_preserved():

    plan = make_plan(
        make_check(trace_id=1),
        make_check(trace_id=2),
    )

    report = validate_run_recommendations(
        plan,
        [
            make_pair(),
            make_pair(
                baseline_id=2,
                optimized_id=102,
            ),
        ],
    )

    assert report["unique_validation_target_count"] == 2

    assert (
        report["summary"]["affected_baseline_trace_count"]
        == 2
    )


def test_conflicting_duplicate_baseline_values():

    plan = make_plan(
        make_check(current=0.4),
        make_check(current=0.5),
    )

    report = validate_run_recommendations(
        plan,
        [make_pair()],
    )

    assert report["unique_validation_target_count"] == 1

    assert (
        report["validations"][0]["status"]
        == "indeterminate"
    )


def test_duplicate_procedures_preserved():

    first = make_check()

    second = make_check()

    second["procedure"] = "Inspect relevant passages."

    targets = extract_validation_targets(
        make_plan(first, second)
    )

    assert len(targets) == 1

    assert len(targets[0]["procedures"]) == 2


@pytest.mark.parametrize(
    "target",
    [-1, 1.1, True, None, "1", float("nan")],
)
def test_invalid_numerical_targets(target):

    with pytest.raises(ValueError):

        extract_validation_targets(
            make_plan(
                make_check(target=target)
            )
        )


@pytest.mark.parametrize(
    "trace_id",
    [None, True, 0, -1, "1", 1.0],
)
def test_invalid_target_trace_ids(trace_id):

    with pytest.raises(ValueError):

        extract_validation_targets(
            make_plan(
                make_check(trace_id=trace_id)
            )
        )


@pytest.mark.parametrize(
    "metric",
    [None, "", " ", 123],
)
def test_invalid_metric_names(metric):

    with pytest.raises(ValueError):

        extract_validation_targets(
            make_plan(
                make_check(metric=metric)
            )
        )


@pytest.mark.parametrize(
    "plan",
    [
        None,
        [],
        {"rag_improvements": {}},
        {"rag_improvements": [None]},
        {"rag_improvements": [{}]},
        {
            "rag_improvements": [
                {
                    "group_code": "test",
                    "validation_checks": {},
                }
            ]
        },
    ],
)
def test_invalid_plan_structures(plan):

    with pytest.raises(ValueError):

        extract_validation_targets(plan)


def test_duplicate_baseline_pair_rejected():

    with pytest.raises(ValueError):

        build_pair_index(
            [make_pair(), make_pair()]
        )


def test_duplicate_optimized_pair_rejected():

    with pytest.raises(ValueError):

        build_pair_index([
            make_pair(),
            make_pair(
                baseline_id=2,
                optimized_id=101,
            ),
        ])


def test_duplicate_evaluation_result_rejected():

    with pytest.raises(ValueError):

        build_result_index([
            {"trace_id": 1},
            {"trace_id": 1},
        ])


@pytest.mark.parametrize(
    "value",
    [None, True, 0, -1, "1"],
)
def test_invalid_pair_identity(value):

    with pytest.raises(ValueError):

        build_pair_index([
            make_pair(baseline_id=value)
        ])


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (1, 0, "target_achieved"),
        (3, 0, "target_achieved"),
        (3, 1, "partially_achieved"),
        (2, 2, "no_improvement"),
        (1, 3, "regressed"),
        (0, 0, "already_satisfied"),
        (0, 1, "regressed"),
    ],
)
def test_positive_claim_validation(
    before,
    after,
    expected,
):

    result = validate_claim_inputs(
        make_claim_inputs(before, after)
    )

    assert result["status"] == expected

    assert result["baseline_value"] == before

    assert result["optimized_value"] == after

    assert result["absolute_change"] == after - before

    assert result["automatically_validated"] is True


@pytest.mark.parametrize(
    "field,value",
    [
        ("total_claims", 2),
        ("total_claims", True),
        ("supported_claims", 0),
        ("contradicted_claims", 1),
        ("unverifiable_claims", 1),
        ("claims", []),
        ("claims", None),
        ("faithfulness_score", 0.5),
        ("numerical_audit", None),
    ],
)
def test_inconsistent_claim_details(field, value):

    inputs = make_claim_inputs()

    after = inputs[4]

    after["faithfulness_details"][field] = value

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"

    assert result["automatically_validated"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "requires_review"),
        ("status", "not_evaluated"),
        ("usable_for_diagnosis", False),
        ("requires_review", True),
        ("diagnostic_score", None),
        ("raw_score", 0.5),
    ],
)
def test_claim_reliability_safeguards(field, value):

    inputs = make_claim_inputs()

    inputs[4]["faithfulness_reliability"][field] = value

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"


@pytest.mark.parametrize(
    "field,value",
    [
        ("faithfulness_used_for_diagnosis", False),
        ("requires_evaluator_review", True),
        ("findings", None),
        ("findings", [{}]),
        (
            "findings",
            [{"code": "contradicted_claim"}],
        ),
    ],
)
def test_claim_diagnosis_safeguards(field, value):

    inputs = make_claim_inputs()

    inputs[4]["diagnosis"][field] = value

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"


def test_numerical_audit_warning():

    inputs = make_claim_inputs()

    inputs[4]["faithfulness_details"]["numerical_audit"] = {
        "status": "numerical_discrepancy",
        "requires_review": True,
    }

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"


@pytest.mark.parametrize(
    "transition",
    [
        "persistent",
        "newly_introduced",
        "no_detected_failure",
        "indeterminate",
        None,
    ],
)
def test_inconsistent_claim_transition(transition):

    inputs = make_claim_inputs()

    inputs[2]["transitions"]["contradicted_claim"][
        "status"
    ] = transition

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"


def test_missing_claim_resolution():

    plan, pair, _, before, after = make_claim_inputs()

    report = validate_run_recommendations(
        plan,
        [pair],
        baseline_results=[before],
        optimized_results=[after],
    )

    assert (
        report["validations"][0]["status"]
        == "indeterminate"
    )


def test_claim_resolution_identity_mismatch():

    inputs = make_claim_inputs()

    inputs[2]["optimized_trace_id"] = 999

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"

    assert (
        "failure_resolution_identity_mismatch"
        in result["exclusion_reasons"]
    )


def test_missing_claim_evaluation_results():

    plan, pair, resolution, _, _ = make_claim_inputs()

    report = validate_run_recommendations(
        plan,
        [pair],
        [resolution],
    )

    assert (
        report["validations"][0]["status"]
        == "indeterminate"
    )


def test_claim_metric_not_comparable():

    inputs = make_claim_inputs()

    inputs[1]["metric_comparisons"]["faithfulness_score"][
        "comparable"
    ] = False

    result = validate_claim_inputs(inputs)

    assert result["status"] == "indeterminate"


def test_latency_target_achieved():

    result = validate_one(
        metric="generation_time_seconds",
        before=2.0,
        after=0.8,
        target=1.0,
    )

    assert result["status"] == "target_achieved"

    assert result["absolute_change"] == -1.2


def test_latency_target_regressed():

    result = validate_one(
        metric="generation_time_seconds",
        before=2.0,
        after=3.0,
        target=1.0,
    )

    assert result["status"] == "regressed"


def test_empty_report():

    report = validate_run_recommendations(
        {},
        [],
    )

    summary = report["summary"]

    assert summary["total_target_count"] == 0

    assert summary["target_achievement_rate"] is None

    assert summary["automatic_validation_coverage"] is None

    assert summary["overall_validation_coverage"] is None


def test_all_manual_report():

    report = validate_run_recommendations(
        make_plan(
            make_check(
                "manual_answer_review",
                None,
                None,
            )
        ),
        [],
    )

    summary = report["summary"]

    assert summary["manual_review_count"] == 1

    assert summary["automatically_validated_count"] == 0

    assert summary["automatic_validation_coverage"] is None

    assert summary["overall_validation_coverage"] == 0

    assert summary["target_achievement_rate"] is None


def test_all_indeterminate_report():

    report = validate_run_recommendations(
        make_plan(make_check()),
        [],
    )

    summary = report["summary"]

    assert summary["indeterminate_count"] == 1

    assert summary["automatic_validation_coverage"] == 0

    assert summary["target_achievement_rate"] is None


def test_already_satisfied_excluded_from_achievement_rate():

    report = validate_run_recommendations(
        make_plan(
            make_check(current=1.0)
        ),
        [make_pair(before=1.0)],
    )

    summary = report["summary"]

    assert summary["already_satisfied_count"] == 1

    assert summary["automatic_validation_coverage"] == 1.0

    assert summary["target_achievement_rate"] is None


def test_summary_rates():

    plan = make_plan(
        make_check(trace_id=1),
        make_check(trace_id=2),
        make_check(trace_id=3),
        make_check(
            "manual_answer_review",
            None,
            None,
            trace_id=4,
        ),
    )

    pairs = [
        make_pair(),
        make_pair(
            after=0.8,
            baseline_id=2,
            optimized_id=102,
        ),
    ]

    report = validate_run_recommendations(
        plan,
        pairs,
    )

    summary = report["summary"]

    assert summary["total_target_count"] == 4

    assert summary["target_achieved_count"] == 1

    assert summary["partially_achieved_count"] == 1

    assert summary["indeterminate_count"] == 1

    assert summary["manual_review_count"] == 1

    assert summary["target_achievement_rate"] == 0.5

    assert summary["automatic_validation_coverage"] == 0.6667

    assert summary["overall_validation_coverage"] == 0.5


def test_status_accounting():

    report = validate_run_recommendations(
        make_plan(make_check()),
        [make_pair()],
    )

    summary = report["summary"]

    assert set(summary["status_counts"]) == set(
        VALIDATION_STATUSES
    )

    assert sum(
        summary["status_counts"].values()
    ) == summary["total_target_count"]


def test_no_action_implementation_assumption():

    report = validate_run_recommendations(
        make_plan(make_check()),
        [make_pair()],
    )

    assert all(
        item["action_implementation_verified"] is False
        for item in report["validations"]
    )


def test_input_immutability():

    plan = make_plan(make_check())

    pairs = [make_pair()]

    original_plan = deepcopy(plan)

    original_pairs = deepcopy(pairs)

    validate_run_recommendations(
        plan,
        pairs,
    )

    assert plan == original_plan

    assert pairs == original_pairs


def test_claim_input_immutability():

    inputs = make_claim_inputs()

    original = deepcopy(inputs)

    validate_claim_inputs(inputs)

    assert inputs == original


def test_repeatable_validation():

    plan = make_plan(make_check())

    pairs = [make_pair()]

    assert validate_run_recommendations(
        plan,
        pairs,
    ) == validate_run_recommendations(
        plan,
        pairs,
    )
