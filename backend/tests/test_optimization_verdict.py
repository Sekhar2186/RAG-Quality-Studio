
from copy import deepcopy
from dataclasses import FrozenInstanceError
from itertools import product

import pytest

from app.services.optimization_verdict_service import (
    VerdictPolicy,
    VERDICT_STATUSES,
    QUALITY_METRICS,
    DEFAULT_REQUIRED_METRICS,
    valid_number,
    valid_count,
    safe_rate,
    classify_meaningful_change,
    expected_resolution_status,
    determine_verdict,
    generate_optimization_verdict,
)

from app.services.comparison_eligibility_service import (
    METRIC_NAMES,
)

from app.services.failure_resolution_service import (
    FAILURE_SIGNALS,
    RESOLUTION_STATUSES,
)


def make_inputs(count=5):

    matching = {
        "baseline_trace_count": count,
        "optimized_trace_count": count,
        "matched_count": count,
        "matched_pairs": [],
    }

    eligibility = []
    comparisons = []
    resolutions = []

    for trace_id in range(1, count + 1):

        identity = {
            "baseline_trace_id": trace_id,
            "optimized_trace_id": trace_id + 100,
        }

        matching["matched_pairs"].append(
            dict(identity)
        )

        eligibility.append({
            **identity,
            "reference_compatibility": {
                "status": "compatible",
            },
            "relevance_compatibility": {
                "status": "compatible",
            },
            "context_consistency": {
                "status": "shared_contexts_consistent",
            },
        })

        comparisons.append({
            **identity,
            "metric_comparisons": {
                metric: {
                    "comparable": True,
                    "baseline_value": 0.8,
                    "optimized_value": 0.8,
                    "exclusion_reasons": [],
                }
                for metric in METRIC_NAMES
            },
        })

        resolutions.append({
            **identity,
            "transitions": {
                signal: {
                    "status": "no_detected_failure",
                    "baseline_detected": False,
                    "optimized_detected": False,
                }
                for signal in FAILURE_SIGNALS
            },
        })

    return [
        matching,
        eligibility,
        comparisons,
        resolutions,
        {"validations": []},
    ]


@pytest.fixture
def inputs():

    return make_inputs()


def evaluate(inputs, policy=None):

    return generate_optimization_verdict(
        *inputs,
        policy=policy,
    )


def set_metric(
    inputs,
    metric,
    before,
    after,
    index=0,
):

    item = inputs[2][index][
        "metric_comparisons"
    ][metric]

    item["baseline_value"] = before
    item["optimized_value"] = after


def set_all_metrics(
    inputs,
    metric,
    before,
    after,
):

    for index in range(len(inputs[2])):

        set_metric(
            inputs,
            metric,
            before,
            after,
            index,
        )


def exclude_metric(
    inputs,
    metric,
    index=0,
    reasons=None,
):

    item = inputs[2][index][
        "metric_comparisons"
    ][metric]

    item["comparable"] = False

    item["exclusion_reasons"] = (
        reasons
        if reasons is not None
        else ["missing_metric_value"]
    )


def set_transition(
    inputs,
    signal,
    before,
    after,
    index=0,
):

    inputs[3][index]["transitions"][
        signal
    ] = {
        "baseline_detected": before,
        "optimized_detected": after,
        "status": expected_resolution_status(
            before,
            after,
        ),
    }


def add_validation(
    inputs,
    baseline_id=1,
    optimized_id=101,
    metric="recall_at_k",
    target=1.0,
    status="target_achieved",
    automatic=True,
    baseline_satisfied=False,
):

    inputs[4]["validations"].append({
        "baseline_trace_id": baseline_id,
        "optimized_trace_id": optimized_id,
        "metric": metric,
        "target": target,
        "status": status,
        "automatically_validated": automatic,
        "baseline_target_satisfied":
            baseline_satisfied,
    })


# ==================================================
# POLICY VALIDATION
# ==================================================


def test_default_policy():

    policy = VerdictPolicy()

    assert policy.minimum_matched_pairs == 5
    assert policy.minimum_matching_coverage == 0.8
    assert policy.minimum_metric_coverage == 0.8
    assert policy.minimum_failure_coverage == 0.8
    assert policy.minimum_validation_coverage == 0.8
    assert policy.minimum_quality_change == 0.01
    assert policy.minimum_latency_change == 0.1
    assert policy.required_metrics == DEFAULT_REQUIRED_METRICS
    assert policy.require_latency is False
    assert policy.require_complete_matching is False
    assert policy.block_changed_benchmark is True


def test_policy_serialization():

    policy = VerdictPolicy()

    result = policy.to_dict()

    assert result["minimum_matched_pairs"] == 5

    assert result["required_metrics"] == list(
        DEFAULT_REQUIRED_METRICS
    )

    assert isinstance(
        result["required_metrics"],
        list,
    )


def test_policy_is_immutable():

    policy = VerdictPolicy()

    with pytest.raises(FrozenInstanceError):

        policy.minimum_matched_pairs = 10


@pytest.mark.parametrize(
    "value",
    [0, -1, True, False, 1.5, "5", None],
)
def test_invalid_minimum_matched_pairs(value):

    with pytest.raises(ValueError):

        VerdictPolicy(
            minimum_matched_pairs=value
        )


@pytest.mark.parametrize(
    "field",
    [
        "minimum_matching_coverage",
        "minimum_metric_coverage",
        "minimum_failure_coverage",
        "minimum_validation_coverage",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        0,
        -0.1,
        1.1,
        True,
        "0.8",
        None,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_coverage_policy(field, value):

    with pytest.raises(ValueError):

        VerdictPolicy(**{field: value})


@pytest.mark.parametrize(
    "value",
    [
        0,
        -0.01,
        1.1,
        True,
        None,
        "0.01",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_quality_threshold(value):

    with pytest.raises(ValueError):

        VerdictPolicy(
            minimum_quality_change=value
        )


@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        True,
        None,
        "0.1",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_latency_threshold(value):

    with pytest.raises(ValueError):

        VerdictPolicy(
            minimum_latency_change=value
        )


@pytest.mark.parametrize(
    "metrics",
    [
        (),
        [],
        ["recall_at_k"],
        ("unknown_metric",),
        ("generation_time_seconds",),
        ("recall_at_k", "recall_at_k"),
        (1,),
        None,
        "recall_at_k",
    ],
)
def test_invalid_required_metrics(metrics):

    with pytest.raises(ValueError):

        VerdictPolicy(
            required_metrics=metrics
        )


@pytest.mark.parametrize(
    "field",
    [
        "require_latency",
        "require_complete_matching",
        "block_changed_benchmark",
    ],
)
@pytest.mark.parametrize(
    "value",
    [0, 1, None, "true"],
)
def test_invalid_boolean_policy(field, value):

    with pytest.raises(ValueError):

        VerdictPolicy(**{field: value})


def test_custom_policy():

    policy = VerdictPolicy(
        minimum_matched_pairs=2,
        minimum_matching_coverage=1.0,
        minimum_metric_coverage=0.9,
        minimum_failure_coverage=0.9,
        minimum_validation_coverage=1.0,
        minimum_quality_change=0.05,
        minimum_latency_change=0.5,
        required_metrics=("recall_at_k",),
        require_latency=True,
        require_complete_matching=True,
        block_changed_benchmark=False,
    )

    assert policy.minimum_matched_pairs == 2
    assert policy.minimum_quality_change == 0.05
    assert policy.require_latency is True
    assert policy.require_complete_matching is True
    assert policy.block_changed_benchmark is False


# ==================================================
# NUMERICAL UTILITIES
# ==================================================


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, True),
        (1, True),
        (-1, True),
        (0.5, True),
        (True, False),
        (False, False),
        (None, False),
        ("1", False),
        (float("nan"), False),
        (float("inf"), False),
        (float("-inf"), False),
        (10 ** 1000, False),
    ],
)
def test_valid_number(value, expected):

    assert valid_number(value) is expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, True),
        (1, True),
        (100, True),
        (-1, False),
        (True, False),
        (False, False),
        (1.0, False),
        ("1", False),
        (None, False),
    ],
)
def test_valid_count(value, expected):

    assert valid_count(value) is expected


@pytest.mark.parametrize(
    "numerator,denominator,expected",
    [
        (0, 0, None),
        (0, 5, 0.0),
        (1, 3, 0.3333),
        (4, 5, 0.8),
        (5, 5, 1.0),
    ],
)
def test_safe_rate(
    numerator,
    denominator,
    expected,
):

    assert safe_rate(
        numerator,
        denominator,
    ) == expected


# ==================================================
# MEANINGFUL METRIC CHANGES
# ==================================================


@pytest.mark.parametrize(
    "metric",
    QUALITY_METRICS,
)
@pytest.mark.parametrize(
    "before,after,expected",
    [
        (0.5, 0.8, "improved"),
        (0.8, 0.5, "regressed"),
        (0.8, 0.8, "unchanged"),
        (0.8, 0.805, "unchanged"),
        (0.8, 0.795, "unchanged"),
        (0.8, 0.81, "improved"),
        (0.8, 0.79, "regressed"),
        (0.0, 1.0, "improved"),
        (1.0, 0.0, "regressed"),
    ],
)
def test_quality_metric_change(
    metric,
    before,
    after,
    expected,
):

    assert classify_meaningful_change(
        metric,
        before,
        after,
        VerdictPolicy(),
    ) == expected


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (2.0, 1.0, "improved"),
        (1.0, 2.0, "regressed"),
        (1.0, 1.0, "unchanged"),
        (1.0, 1.05, "unchanged"),
        (1.0, 0.95, "unchanged"),
        (1.0, 0.9, "improved"),
        (1.0, 1.1, "regressed"),
        (0.0, 0.0, "unchanged"),
    ],
)
def test_latency_metric_change(
    before,
    after,
    expected,
):

    assert classify_meaningful_change(
        "generation_time_seconds",
        before,
        after,
        VerdictPolicy(),
    ) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        -0.1,
        1.1,
        "0.8",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_quality_metric_values(value):

    assert classify_meaningful_change(
        "recall_at_k",
        0.8,
        value,
        VerdictPolicy(),
    ) == "not_comparable"

    assert classify_meaningful_change(
        "recall_at_k",
        value,
        0.8,
        VerdictPolicy(),
    ) == "not_comparable"


def test_unknown_metric_rejected():

    with pytest.raises(ValueError):

        classify_meaningful_change(
            "unknown_metric",
            0.5,
            0.8,
            VerdictPolicy(),
        )


def test_custom_meaningful_threshold():

    policy = VerdictPolicy(
        minimum_quality_change=0.1
    )

    assert classify_meaningful_change(
        "recall_at_k",
        0.5,
        0.55,
        policy,
    ) == "unchanged"


# ==================================================
# FAILURE TRANSITION TRUTH TABLE
# ==================================================


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (True, True, "persistent"),
        (True, False, "resolved"),
        (False, True, "newly_introduced"),
        (False, False, "no_detected_failure"),
        (None, True, "indeterminate"),
        (None, False, "indeterminate"),
        (True, None, "indeterminate"),
        (False, None, "indeterminate"),
        (None, None, "indeterminate"),
    ],
)
def test_failure_transition_truth_table(
    before,
    after,
    expected,
):

    assert expected_resolution_status(
        before,
        after,
    ) == expected


@pytest.mark.parametrize(
    "value",
    [0, 1, "true", "false", [], {}],
)
def test_invalid_failure_state(value):

    with pytest.raises(ValueError):

        expected_resolution_status(
            value,
            None,
        )

    with pytest.raises(ValueError):

        expected_resolution_status(
            None,
            value,
        )


# ==================================================
# VERDICT DECISION RULES
# ==================================================


@pytest.mark.parametrize(
    "sufficient,positive,negative,aggregate,"
    "latency_positive,latency_negative,expected",
    [
        (
            True, True, False, True,
            False, False, "improved",
        ),
        (
            True, True, True, True,
            False, False,
            "improved_with_regressions",
        ),
        (
            True, True, True, False,
            False, False, "mixed_results",
        ),
        (
            True, False, True, False,
            False, False, "regressed",
        ),
        (
            True, False, False, False,
            False, False,
            "no_meaningful_change",
        ),
        (
            True, False, False, False,
            True, False, "improved",
        ),
        (
            True, False, False, False,
            False, True, "regressed",
        ),
        (
            True, False, False, False,
            True, True, "mixed_results",
        ),
        (
            True, True, False, True,
            False, True,
            "improved_with_regressions",
        ),
        (
            True, False, True, False,
            True, False, "mixed_results",
        ),
    ],
)
def test_verdict_decision_rules(
    sufficient,
    positive,
    negative,
    aggregate,
    latency_positive,
    latency_negative,
    expected,
):

    assert determine_verdict(
        sufficient,
        positive,
        negative,
        aggregate,
        latency_positive,
        latency_negative,
    ) == expected


@pytest.mark.parametrize(
    "flags",
    list(product([False, True], repeat=5)),
)
def test_insufficient_evidence_overrides_changes(
    flags,
):

    assert determine_verdict(
        False,
        *flags,
    ) == "insufficient_evidence"


# ==================================================
# MATCHING EVIDENCE
# ==================================================


@pytest.mark.parametrize(
    "count",
    [0, 1, 2, 3, 4],
)
def test_insufficient_matched_questions(count):

    result = evaluate(make_inputs(count))

    assert result["verdict"] == "insufficient_evidence"

    assert (
        "insufficient_matched_questions"
        in result["blocking_reasons"]
    )


def test_minimum_matched_questions_boundary(inputs):

    result = evaluate(inputs)

    assert result["evidence_sufficient"] is True


@pytest.mark.parametrize(
    "field,reason",
    [
        (
            "baseline_trace_count",
            "insufficient_baseline_matching_coverage",
        ),
        (
            "optimized_trace_count",
            "insufficient_optimized_matching_coverage",
        ),
    ],
)
def test_insufficient_matching_coverage(
    inputs,
    field,
    reason,
):

    inputs[0][field] = 10

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert reason in result["blocking_reasons"]


def test_exact_matching_coverage_boundary():

    inputs = make_inputs(8)

    inputs[0]["baseline_trace_count"] = 10
    inputs[0]["optimized_trace_count"] = 10

    result = evaluate(inputs)

    assert result["evidence_sufficient"] is True

    assert result["evidence"]["matching"][
        "baseline_matching_coverage"
    ] == 0.8

    assert (
        "benchmark_matching_is_incomplete"
        in result["warnings"]
    )


def test_complete_matching_required(inputs):

    inputs[0]["optimized_trace_count"] = 6

    result = evaluate(
        inputs,
        VerdictPolicy(
            require_complete_matching=True
        ),
    )

    assert (
        "complete_matching_required"
        in result["blocking_reasons"]
    )


def test_custom_minimum_matched_questions():

    result = evaluate(
        make_inputs(2),
        VerdictPolicy(
            minimum_matched_pairs=2
        ),
    )

    assert result["evidence_sufficient"] is True


@pytest.mark.parametrize(
    "field",
    [
        "baseline_trace_count",
        "optimized_trace_count",
        "matched_count",
    ],
)
@pytest.mark.parametrize(
    "value",
    [-1, True, None, "5", 5.0],
)
def test_invalid_matching_counts(
    inputs,
    field,
    value,
):

    inputs[0][field] = value

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_matched_count_exceeds_trace_count(inputs):

    inputs[0]["matched_count"] = 6

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_matching_count_disagrees_with_pairs(inputs):

    inputs[0]["matched_count"] = 4

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_duplicate_matching_pair_rejected(inputs):

    inputs[0]["matched_pairs"][1] = deepcopy(
        inputs[0]["matched_pairs"][0]
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


# ==================================================
# BENCHMARK COMPATIBILITY
# ==================================================


@pytest.mark.parametrize(
    "section,status,reason,output_key",
    [
        (
            "reference_compatibility",
            "changed_reference",
            "reference_answers_changed",
            "changed_reference_trace_ids",
        ),
        (
            "relevance_compatibility",
            "changed_relevance_labels",
            "relevance_labels_changed",
            "changed_relevance_trace_ids",
        ),
        (
            "context_consistency",
            "changed_context_content",
            "shared_context_content_changed",
            "changed_context_trace_ids",
        ),
    ],
)
def test_changed_benchmark_blocked(
    inputs,
    section,
    status,
    reason,
    output_key,
):

    inputs[1][0][section]["status"] = status

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert reason in result["blocking_reasons"]

    assert result["evidence"]["benchmark"][
        output_key
    ] == [1]


@pytest.mark.parametrize(
    "section,status,warning",
    [
        (
            "reference_compatibility",
            "changed_reference",
            "reference_answers_changed",
        ),
        (
            "relevance_compatibility",
            "changed_relevance_labels",
            "relevance_labels_changed",
        ),
        (
            "context_consistency",
            "changed_context_content",
            "shared_context_content_changed",
        ),
    ],
)
def test_changed_benchmark_warning_policy(
    inputs,
    section,
    status,
    warning,
):

    inputs[1][0][section]["status"] = status

    result = evaluate(
        inputs,
        VerdictPolicy(
            block_changed_benchmark=False
        ),
    )

    assert warning in result["warnings"]

    assert warning not in result["blocking_reasons"]


@pytest.mark.parametrize(
    "section",
    [
        "reference_compatibility",
        "relevance_compatibility",
        "context_consistency",
    ],
)
def test_missing_benchmark_section_rejected(
    inputs,
    section,
):

    del inputs[1][0][section]

    with pytest.raises(ValueError):

        evaluate(inputs)


# ==================================================
# METRIC EVIDENCE
# ==================================================


@pytest.mark.parametrize(
    "metric",
    DEFAULT_REQUIRED_METRICS,
)
def test_required_metric_coverage_blocked(
    inputs,
    metric,
):

    exclude_metric(inputs, metric, 0)
    exclude_metric(inputs, metric, 1)

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert (
        f"insufficient_metric_coverage:{metric}"
        in result["blocking_reasons"]
    )

    assert result["evidence"]["metrics"][
        "metrics"
    ][metric]["comparison_coverage"] == 0.6


@pytest.mark.parametrize(
    "metric",
    DEFAULT_REQUIRED_METRICS,
)
def test_required_metric_coverage_boundary(
    inputs,
    metric,
):

    exclude_metric(inputs, metric, 0)

    result = evaluate(inputs)

    assert result["evidence_sufficient"] is True

    assert result["evidence"]["metrics"][
        "metrics"
    ][metric]["comparison_coverage"] == 0.8


@pytest.mark.parametrize(
    "metric",
    QUALITY_METRICS,
)
def test_aggregate_quality_improvement(
    inputs,
    metric,
):

    set_all_metrics(
        inputs,
        metric,
        0.4,
        0.9,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "improved"

    evidence = result["evidence"]["metrics"]

    assert metric in evidence[
        "aggregate_improved_quality_metrics"
    ]

    assert evidence["metrics"][metric][
        "improved_pair_count"
    ] == 5


@pytest.mark.parametrize(
    "metric",
    QUALITY_METRICS,
)
def test_aggregate_quality_regression(
    inputs,
    metric,
):

    set_all_metrics(
        inputs,
        metric,
        0.9,
        0.4,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "regressed"

    assert metric in result["evidence"]["metrics"][
        "aggregate_regressed_quality_metrics"
    ]


def test_hidden_individual_regression(inputs):

    set_all_metrics(
        inputs,
        "recall_at_k",
        0.4,
        1.0,
    )

    set_metric(
        inputs,
        "recall_at_k",
        1.0,
        0.2,
        4,
    )

    result = evaluate(inputs)

    assert (
        result["verdict"]
        == "improved_with_regressions"
    )

    metric = result["evidence"]["metrics"][
        "metrics"
    ]["recall_at_k"]

    assert metric["baseline_mean"] == 0.52
    assert metric["optimized_mean"] == 0.84
    assert metric["absolute_change"] == 0.32
    assert metric["improved_pair_count"] == 4
    assert metric["regressed_pair_count"] == 1
    assert metric["regressed_trace_ids"] == [5]


def test_opposing_trace_changes(inputs):

    set_metric(
        inputs,
        "recall_at_k",
        0.4,
        0.8,
        0,
    )

    set_metric(
        inputs,
        "recall_at_k",
        0.8,
        0.4,
        1,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "mixed_results"

    assert result["decision_signals"][
        "positive_quality_evidence"
    ] is True

    assert result["decision_signals"][
        "negative_quality_evidence"
    ] is True


def test_excluded_values_not_used_in_mean(inputs):

    set_metric(
        inputs,
        "recall_at_k",
        0.0,
        1.0,
        0,
    )

    exclude_metric(
        inputs,
        "recall_at_k",
        0,
    )

    result = evaluate(inputs)

    metric = result["evidence"]["metrics"][
        "metrics"
    ]["recall_at_k"]

    assert metric["baseline_mean"] == 0.8
    assert metric["optimized_mean"] == 0.8
    assert metric["absolute_change"] == 0.0
    assert metric["excluded_trace_ids"] == [1]


def test_exclusion_reasons_deduplicated(inputs):

    exclude_metric(
        inputs,
        "recall_at_k",
        0,
        [
            "missing_metric_value",
            "missing_metric_value",
        ],
    )

    result = evaluate(inputs)

    reasons = result["evidence"]["metrics"][
        "metrics"
    ]["recall_at_k"]["exclusion_reason_counts"]

    assert reasons == {
        "missing_metric_value": 1
    }


def test_missing_metric_comparison(inputs):

    del inputs[2][0]["metric_comparisons"][
        "recall_at_k"
    ]

    result = evaluate(inputs)

    metric = result["evidence"]["metrics"][
        "metrics"
    ]["recall_at_k"]

    assert metric["excluded_pair_count"] == 1

    assert metric["exclusion_reason_counts"] == {
        "metric_comparison_missing": 1
    }


def test_invalid_comparable_metric_value(inputs):

    set_metric(
        inputs,
        "recall_at_k",
        0.8,
        float("nan"),
    )

    result = evaluate(inputs)

    metric = result["evidence"]["metrics"][
        "metrics"
    ]["recall_at_k"]

    assert metric["excluded_pair_count"] == 1

    assert metric["exclusion_reason_counts"] == {
        "invalid_comparison_values": 1
    }


def test_all_metric_values_excluded(inputs):

    for index in range(5):

        exclude_metric(
            inputs,
            "faithfulness_score",
            index,
        )

    result = evaluate(inputs)

    metric = result["evidence"]["metrics"][
        "metrics"
    ]["faithfulness_score"]

    assert metric["baseline_mean"] is None
    assert metric["optimized_mean"] is None
    assert metric["absolute_change"] is None

    assert metric["meaningful_direction"] == (
        "not_comparable"
    )


def test_metric_pair_counts_reconcile(inputs):

    exclude_metric(
        inputs,
        "recall_at_k",
        0,
    )

    result = evaluate(inputs)

    for metric in result["evidence"]["metrics"][
        "metrics"
    ].values():

        assert (
            metric["comparable_pair_count"]
            + metric["excluded_pair_count"]
            == 5
        )

        assert (
            metric["improved_pair_count"]
            + metric["regressed_pair_count"]
            + metric["unchanged_pair_count"]
            == metric["comparable_pair_count"]
        )


# ==================================================
# FAILURE EVIDENCE
# ==================================================


@pytest.mark.parametrize(
    "signal",
    FAILURE_SIGNALS,
)
def test_resolved_failure_supports_improvement(
    inputs,
    signal,
):

    set_transition(
        inputs,
        signal,
        True,
        False,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "improved"

    assert result["evidence"]["failures"][
        "resolved_trace_ids"
    ] == [1]


@pytest.mark.parametrize(
    "signal",
    FAILURE_SIGNALS,
)
def test_new_failure_supports_regression(
    inputs,
    signal,
):

    set_transition(
        inputs,
        signal,
        False,
        True,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "regressed"

    assert result["evidence"]["failures"][
        "new_failure_trace_ids"
    ] == [1]


@pytest.mark.parametrize(
    "signal",
    FAILURE_SIGNALS,
)
def test_persistent_failure_warning(
    inputs,
    signal,
):

    set_transition(
        inputs,
        signal,
        True,
        True,
    )

    result = evaluate(inputs)

    assert (
        result["verdict"]
        == "no_meaningful_change"
    )

    assert (
        "persistent_failures_remain"
        in result["warnings"]
    )


@pytest.mark.parametrize(
    "signal",
    FAILURE_SIGNALS,
)
def test_indeterminate_failure_coverage(
    inputs,
    signal,
):

    for index in (0, 1):

        set_transition(
            inputs,
            signal,
            None,
            None,
            index,
        )

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert (
        f"insufficient_failure_coverage:{signal}"
        in result["blocking_reasons"]
    )


@pytest.mark.parametrize(
    "signal",
    [
        "citation_failure",
        "contradicted_claim",
    ],
)
def test_critical_new_failure(
    inputs,
    signal,
):

    set_transition(
        inputs,
        signal,
        False,
        True,
    )

    result = evaluate(inputs)

    assert result["decision_signals"][
        "critical_new_failures_detected"
    ] is True

    assert (
        "critical_new_failure_signals_detected"
        in result["warnings"]
    )


def test_noncritical_new_failure(inputs):

    set_transition(
        inputs,
        "retrieval_ranking_issue",
        False,
        True,
    )

    result = evaluate(inputs)

    assert result["decision_signals"][
        "critical_new_failures_detected"
    ] is False


def test_missing_transition_is_indeterminate(inputs):

    del inputs[3][0]["transitions"][
        "unsupported_claim"
    ]

    result = evaluate(inputs)

    signal = result["evidence"]["failures"][
        "signals"
    ]["unsupported_claim"]

    assert signal["status_counts"][
        "indeterminate"
    ] == 1

    assert signal["comparison_coverage"] == 0.8


def test_inconsistent_transition_rejected(inputs):

    inputs[3][0]["transitions"][
        "unsupported_claim"
    ]["status"] = "resolved"

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_unknown_transition_status_rejected(inputs):

    inputs[3][0]["transitions"][
        "unsupported_claim"
    ]["status"] = "unknown"

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_failure_trace_ids_deduplicated(inputs):

    set_transition(
        inputs,
        "unsupported_claim",
        True,
        False,
    )

    set_transition(
        inputs,
        "low_faithfulness",
        True,
        False,
    )

    result = evaluate(inputs)

    evidence = result["evidence"]["failures"]

    assert evidence["resolved_trace_ids"] == [1]

    assert evidence["resolved_signal_count"] == 2


def test_failure_counts_reconcile(inputs):

    set_transition(
        inputs,
        "unsupported_claim",
        None,
        None,
    )

    result = evaluate(inputs)

    for signal in result["evidence"]["failures"][
        "signals"
    ].values():

        assert sum(
            signal["status_counts"].values()
        ) == 5

        assert set(
            signal["status_counts"]
        ) == set(RESOLUTION_STATUSES)


# ==================================================
# RECOMMENDATION VALIDATION
# ==================================================


def test_empty_recommendations(inputs):

    result = evaluate(inputs)

    evidence = result["evidence"][
        "recommendations"
    ]

    assert evidence["total_target_count"] == 0

    assert evidence[
        "automatic_validation_coverage"
    ] is None

    assert evidence[
        "target_achievement_rate"
    ] is None

    assert evidence["sufficient"] is True


def test_achieved_recommendation_target(inputs):

    add_validation(inputs)

    result = evaluate(inputs)

    evidence = result["evidence"][
        "recommendations"
    ]

    assert evidence["total_target_count"] == 1

    assert evidence[
        "automatically_validated_count"
    ] == 1

    assert evidence[
        "target_achievement_rate"
    ] == 1.0


def test_already_satisfied_target_not_new_achievement(
    inputs,
):

    add_validation(
        inputs,
        baseline_satisfied=True,
    )

    result = evaluate(inputs)

    assert result["evidence"][
        "recommendations"
    ]["target_achievement_rate"] is None


def test_recommendation_regression(inputs):

    add_validation(
        inputs,
        status="regressed",
    )

    result = evaluate(inputs)

    assert result["verdict"] == "regressed"

    assert result["evidence"][
        "recommendations"
    ]["regressed_trace_ids"] == [1]


def test_manual_review_preserved(inputs):

    add_validation(
        inputs,
        metric="manual_answer_review",
        target=None,
        status="manual_review_required",
        automatic=False,
        baseline_satisfied=None,
    )

    result = evaluate(inputs)

    evidence = result["evidence"][
        "recommendations"
    ]

    assert evidence["manual_review_required"] is True

    assert evidence["manual_review_trace_ids"] == [1]

    assert evidence[
        "automatic_candidate_count"
    ] == 0

    assert evidence[
        "automatic_validation_coverage"
    ] is None

    assert (
        "manual_recommendation_review_pending"
        in result["warnings"]
    )


def test_indeterminate_recommendation_blocks(inputs):

    add_validation(
        inputs,
        status="indeterminate",
        automatic=False,
        baseline_satisfied=None,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert (
        "insufficient_recommendation_validation_coverage"
        in result["blocking_reasons"]
    )


def test_recommendation_coverage_boundary(inputs):

    for trace_id in range(1, 5):

        add_validation(
            inputs,
            baseline_id=trace_id,
            optimized_id=trace_id + 100,
        )

    add_validation(
        inputs,
        baseline_id=5,
        optimized_id=105,
        status="indeterminate",
        automatic=False,
        baseline_satisfied=None,
    )

    result = evaluate(inputs)

    evidence = result["evidence"][
        "recommendations"
    ]

    assert evidence[
        "automatic_validation_coverage"
    ] == 0.8

    assert evidence["sufficient"] is True


def test_manual_review_excluded_from_automatic_coverage(
    inputs,
):

    add_validation(inputs)

    add_validation(
        inputs,
        metric="manual_answer_review",
        target=None,
        status="manual_review_required",
        automatic=False,
    )

    result = evaluate(inputs)

    evidence = result["evidence"][
        "recommendations"
    ]

    assert evidence["total_target_count"] == 2

    assert evidence["automatic_candidate_count"] == 1

    assert evidence[
        "automatic_validation_coverage"
    ] == 1.0


def test_duplicate_recommendation_target_rejected(
    inputs,
):

    add_validation(inputs)
    add_validation(inputs)

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_invalid_recommendation_status(inputs):

    add_validation(
        inputs,
        status="unknown",
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


@pytest.mark.parametrize(
    "value",
    [None, 0, 1, "true"],
)
def test_invalid_automatic_validation_flag(
    inputs,
    value,
):

    add_validation(
        inputs,
        automatic=value,
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_inconsistent_automatic_validation_flag(inputs):

    add_validation(
        inputs,
        status="indeterminate",
        automatic=True,
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_automatic_validation_pair_mismatch(inputs):

    add_validation(
        inputs,
        optimized_id=999,
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_automatic_validation_unmatched_trace(inputs):

    add_validation(
        inputs,
        baseline_id=99,
        optimized_id=199,
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


# ==================================================
# LATENCY TRADE-OFFS
# ==================================================


def test_latency_only_improvement(inputs):

    set_all_metrics(
        inputs,
        "generation_time_seconds",
        2.0,
        1.0,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "improved"

    assert result["decision_signals"][
        "latency_improvement"
    ] is True

    assert result["decision_signals"][
        "positive_quality_evidence"
    ] is False


def test_latency_only_regression(inputs):

    set_all_metrics(
        inputs,
        "generation_time_seconds",
        1.0,
        2.0,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "regressed"


def test_quality_improvement_latency_regression(inputs):

    set_all_metrics(
        inputs,
        "recall_at_k",
        0.4,
        1.0,
    )

    set_all_metrics(
        inputs,
        "generation_time_seconds",
        1.0,
        2.0,
    )

    result = evaluate(inputs)

    assert (
        result["verdict"]
        == "improved_with_regressions"
    )


def test_quality_regression_latency_improvement(inputs):

    set_all_metrics(
        inputs,
        "recall_at_k",
        1.0,
        0.4,
    )

    set_all_metrics(
        inputs,
        "generation_time_seconds",
        2.0,
        1.0,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "mixed_results"


def test_optional_latency_unavailable(inputs):

    for index in range(5):

        exclude_metric(
            inputs,
            "generation_time_seconds",
            index,
        )

    result = evaluate(inputs)

    assert result["evidence_sufficient"] is True

    assert (
        "latency_comparison_coverage_is_insufficient"
        in result["warnings"]
    )


def test_required_latency_unavailable(inputs):

    for index in range(5):

        exclude_metric(
            inputs,
            "generation_time_seconds",
            index,
        )

    result = evaluate(
        inputs,
        VerdictPolicy(
            require_latency=True
        ),
    )

    assert result["verdict"] == "insufficient_evidence"

    assert (
        "insufficient_metric_coverage:generation_time_seconds"
        in result["blocking_reasons"]
    )


def test_individual_latency_regression_retained(inputs):

    set_all_metrics(
        inputs,
        "generation_time_seconds",
        2.0,
        1.0,
    )

    set_metric(
        inputs,
        "generation_time_seconds",
        1.0,
        2.0,
        4,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "mixed_results"

    assert result["evidence"]["metrics"][
        "latency_regressed_trace_ids"
    ] == [5]


# ==================================================
# PAIR IDENTITY AND INPUT INTEGRITY
# ==================================================


@pytest.mark.parametrize(
    "section",
    [1, 2, 3],
)
def test_missing_pair_rejected(inputs, section):

    inputs[section].pop()

    with pytest.raises(ValueError):

        evaluate(inputs)


@pytest.mark.parametrize(
    "section",
    [1, 2, 3],
)
def test_duplicate_pair_rejected(inputs, section):

    inputs[section][1] = deepcopy(
        inputs[section][0]
    )

    with pytest.raises(ValueError):

        evaluate(inputs)


@pytest.mark.parametrize(
    "section",
    [1, 2, 3],
)
def test_optimized_identity_mismatch(
    inputs,
    section,
):

    inputs[section][0][
        "optimized_trace_id"
    ] = 999

    with pytest.raises(ValueError):

        evaluate(inputs)


@pytest.mark.parametrize(
    "section",
    [1, 2, 3],
)
def test_baseline_identity_mismatch(
    inputs,
    section,
):

    inputs[section][0][
        "baseline_trace_id"
    ] = 999

    with pytest.raises(ValueError):

        evaluate(inputs)


@pytest.mark.parametrize(
    "policy",
    [{}, [], True, "default"],
)
def test_invalid_policy_object(inputs, policy):

    with pytest.raises(ValueError):

        evaluate(inputs, policy)


def test_missing_metric_map_rejected(inputs):

    del inputs[2][0]["metric_comparisons"]

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_missing_transition_map_rejected(inputs):

    del inputs[3][0]["transitions"]

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_missing_recommendation_report_rejected(inputs):

    inputs[4] = None

    with pytest.raises(ValueError):

        evaluate(inputs)


def test_missing_recommendation_list_rejected(inputs):

    inputs[4] = {}

    with pytest.raises(ValueError):

        evaluate(inputs)


# ==================================================
# FINAL OUTPUT GUARANTEES
# ==================================================


def test_unchanged_benchmark(inputs):

    result = evaluate(inputs)

    assert (
        result["verdict"]
        == "no_meaningful_change"
    )

    assert result["evidence_sufficient"] is True

    assert result["blocking_reasons"] == []


def test_input_immutability(inputs):

    original = deepcopy(inputs)

    evaluate(inputs)

    assert inputs == original


def test_deterministic_output(inputs):

    assert evaluate(inputs) == evaluate(inputs)


def test_verdict_output_method(inputs):

    result = evaluate(inputs)

    assert result["method"] == (
        "evidence_aware_optimization_verdict"
    )

    assert result["verdict"] in VERDICT_STATUSES


def test_all_evidence_sections_present(inputs):

    result = evaluate(inputs)

    assert set(result["evidence"]) == {
        "matching",
        "benchmark",
        "metrics",
        "failures",
        "recommendations",
    }


@pytest.mark.parametrize(
    "field",
    [
        "statistical_significance_established",
        "optimization_causation_established",
        "recommended_action_implementation_verified",
        "deployment_readiness_assessed",
    ],
)
def test_unsupported_claims_not_made(
    inputs,
    field,
):

    set_all_metrics(
        inputs,
        "recall_at_k",
        0.4,
        1.0,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "improved"

    assert result[field] is False


def test_provisional_faithfulness_warning(inputs):

    result = evaluate(inputs)

    assert (
        "faithfulness_evidence_is_provisional"
        in result["warnings"]
    )


def test_warning_deduplication(inputs):

    result = evaluate(inputs)

    assert len(result["warnings"]) == len(
        set(result["warnings"])
    )


def test_blocking_reason_deduplication(inputs):

    result = evaluate(make_inputs(0))

    assert len(result["blocking_reasons"]) == len(
        set(result["blocking_reasons"])
    )


def test_empty_benchmark_coverage():

    result = evaluate(make_inputs(0))

    assert result["verdict"] == "insufficient_evidence"

    assert result["evidence"]["matching"][
        "baseline_matching_coverage"
    ] is None

    assert result["evidence"]["matching"][
        "optimized_matching_coverage"
    ] is None


def test_next_actions_present(inputs):

    result = evaluate(inputs)

    assert result["next_actions"]

    assert result["limitations"]


def test_improved_verdict_requires_heldout_confirmation(
    inputs,
):

    set_all_metrics(
        inputs,
        "recall_at_k",
        0.4,
        1.0,
    )

    result = evaluate(inputs)

    assert any(
        "held-out benchmark" in action
        for action in result["next_actions"]
    )


def test_insufficient_evidence_preserves_regressions(
    inputs,
):

    inputs[0]["baseline_trace_count"] = 10

    set_metric(
        inputs,
        "citation_validity",
        1.0,
        0.0,
    )

    set_transition(
        inputs,
        "citation_failure",
        False,
        True,
    )

    result = evaluate(inputs)

    assert result["verdict"] == "insufficient_evidence"

    assert result["decision_signals"][
        "negative_quality_evidence"
    ] is True

    assert result["decision_signals"][
        "critical_new_failures_detected"
    ] is True

    assert result["evidence"]["metrics"][
        "regressed_quality_trace_ids"
    ] == [1]
