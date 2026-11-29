
from copy import deepcopy

import pytest

from app.services.comparison_eligibility_service import (
    assess_pair_eligibility,
    METRIC_NAMES,
)

from app.services.metric_comparison_service import (
    valid_metric_value,
    valid_top_k,
    classify_change,
    calculate_relative_change,
    assess_configuration_compatibility,
    get_diagnostic_faithfulness,
    compare_metric_pair,
    compare_evaluated_pair,
    summarize_metric_comparisons,
)


def make_config(**overrides):

    config = {
        "k": 3,
        "include_semantic": True,
        "include_faithfulness": True,
        "metric_implementation_id": "metrics-v1",
        "semantic_evaluator_id": "embedding-v1",
        "faithfulness_evaluator_id": "judge-v1",
    }

    config.update(overrides)

    return config


def make_trace(trace_id, **overrides):

    trace = {
        "id": trace_id,
        "question": "What is the attendance requirement?",
        "generated_answer": "Attendance must be 75%.",
        "reference_answer": "Attendance must be 75%.",
        "retrieved_contexts": [
            {
                "id": "doc-1",
                "text": "Attendance must be 75%.",
            }
        ],
        "relevant_context_ids": ["doc-1"],
        "citation_ids": ["doc-1"],
        "generation_time_seconds": 1.2,
        "metadata": {
            "benchmark_id": "ATT-001"
        },
    }

    trace.update(overrides)

    return trace


def make_result(
    trace_id,
    score=0.5,
    faithfulness=0.5,
    latency=1.2,
):

    return {
        "trace_id": trace_id,
        "metrics": {
            "precision_at_k": score,
            "recall_at_k": score,
            "reciprocal_rank": score,
            "exact_match": score,
            "citation_validity": score,
            "semantic_similarity": score,
            "faithfulness_score": faithfulness,
            "generation_time_seconds": latency,
        },
        "faithfulness_reliability": {
            "status": "provisional",
            "raw_score": faithfulness,
            "diagnostic_score": faithfulness,
            "usable_for_diagnosis": True,
            "requires_review": False,
        },
    }


def make_comparison(
    baseline=None,
    optimized=None,
    baseline_trace=None,
    optimized_trace=None,
    baseline_config=None,
    optimized_config=None,
    latency_verified=True,
):

    if baseline is None:

        baseline = make_result(1)

    if optimized is None:

        optimized = make_result(
            101,
            score=0.8,
            faithfulness=0.8,
            latency=0.8,
        )

    if baseline_trace is None:

        baseline_trace = make_trace(
            baseline["trace_id"]
        )

    if optimized_trace is None:

        optimized_trace = make_trace(
            optimized["trace_id"]
        )

    if baseline_config is None:

        baseline_config = make_config()

    if optimized_config is None:

        optimized_config = make_config()

    eligibility = assess_pair_eligibility(
        baseline_trace,
        optimized_trace,
    )

    configuration = (
        assess_configuration_compatibility(
            baseline_config,
            optimized_config,
            latency_conditions_verified=(
                latency_verified
            ),
        )
    )

    return compare_evaluated_pair(
        baseline,
        optimized,
        eligibility,
        configuration,
    )


def get_metric(pair, metric):

    return pair["metric_comparisons"][metric]


@pytest.mark.parametrize(
    "value",
    [0, 0.25, 0.5, 1],
)
def test_valid_quality_scores(value):

    assert valid_metric_value(
        "recall_at_k",
        value,
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        -0.1,
        1.1,
        "0.5",
        [],
        {},
        float("nan"),
        float("inf"),
        float("-inf"),
        10 ** 400,
    ],
)
def test_invalid_quality_scores(value):

    assert not valid_metric_value(
        "recall_at_k",
        value,
    )


@pytest.mark.parametrize(
    "value",
    [0, 0.1, 1, 100],
)
def test_valid_latency_values(value):

    assert valid_metric_value(
        "generation_time_seconds",
        value,
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        -1,
        "1.2",
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_latency_values(value):

    assert not valid_metric_value(
        "generation_time_seconds",
        value,
    )


@pytest.mark.parametrize(
    "value",
    [1, 3, 100],
)
def test_valid_top_k(value):

    assert valid_top_k(value)


@pytest.mark.parametrize(
    "value",
    [None, True, 0, -1, 1.5, "3"],
)
def test_invalid_top_k(value):

    assert not valid_top_k(value)


@pytest.mark.parametrize(
    "metric,before,after,expected",
    [
        ("recall_at_k", 0.2, 0.8, "improved"),
        ("recall_at_k", 0.8, 0.2, "regressed"),
        ("recall_at_k", 0.5, 0.5, "unchanged"),
        (
            "generation_time_seconds",
            2.0,
            1.0,
            "improved",
        ),
        (
            "generation_time_seconds",
            1.0,
            2.0,
            "regressed",
        ),
        (
            "generation_time_seconds",
            1.0,
            1.0,
            "unchanged",
        ),
        (
            "recall_at_k",
            0.5,
            0.5000000001,
            "unchanged",
        ),
    ],
)
def test_change_classification(
    metric,
    before,
    after,
    expected,
):

    assert classify_change(
        metric,
        before,
        after,
    ) == expected


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (0.5, 1.0, 100),
        (1.0, 0.5, -50),
        (0.5, 0.5, 0),
        (0, 1, None),
        (0, 0, None),
        (1, 0, -100),
    ],
)
def test_relative_change(
    before,
    after,
    expected,
):

    assert calculate_relative_change(
        before,
        after,
    ) == expected


def test_all_configurations_compatible():

    result = assess_configuration_compatibility(
        make_config(),
        make_config(),
        latency_conditions_verified=True,
    )

    assert all(
        item["compatible"]
        for item in result[
            "metric_compatibility"
        ].values()
    )


def test_different_evaluation_top_k():

    result = make_comparison(
        optimized_config=make_config(k=5)
    )

    for metric in (
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
    ):

        item = get_metric(result, metric)

        assert not item["comparable"]

        assert (
            "incompatible_evaluation_top_k"
            in item["exclusion_reasons"]
        )

    assert get_metric(
        result,
        "exact_match",
    )["comparable"]


def test_different_metric_implementation():

    result = make_comparison(
        optimized_config=make_config(
            metric_implementation_id="metrics-v2"
        )
    )

    for metric in METRIC_NAMES:

        item = get_metric(result, metric)

        if metric == "generation_time_seconds":

            assert item["comparable"]

        else:

            assert not item["comparable"]

            assert (
                "metric_implementation_unverified"
                in item["exclusion_reasons"]
            )


def test_missing_metric_implementation():

    result = make_comparison(
        optimized_config=make_config(
            metric_implementation_id=None
        )
    )

    assert not get_metric(
        result,
        "recall_at_k",
    )["comparable"]


def test_different_semantic_evaluator():

    result = make_comparison(
        optimized_config=make_config(
            semantic_evaluator_id="embedding-v2"
        )
    )

    assert not get_metric(
        result,
        "semantic_similarity",
    )["comparable"]

    assert get_metric(
        result,
        "faithfulness_score",
    )["comparable"]


def test_semantic_evaluation_disabled():

    result = make_comparison(
        optimized_config=make_config(
            include_semantic=False
        )
    )

    assert not get_metric(
        result,
        "semantic_similarity",
    )["comparable"]


def test_different_faithfulness_evaluator():

    result = make_comparison(
        optimized_config=make_config(
            faithfulness_evaluator_id="judge-v2"
        )
    )

    assert not get_metric(
        result,
        "faithfulness_score",
    )["comparable"]

    assert get_metric(
        result,
        "semantic_similarity",
    )["comparable"]


def test_faithfulness_evaluation_disabled():

    result = make_comparison(
        optimized_config=make_config(
            include_faithfulness=False
        )
    )

    assert not get_metric(
        result,
        "faithfulness_score",
    )["comparable"]


def test_unverified_latency_conditions():

    result = make_comparison(
        latency_verified=False
    )

    item = get_metric(
        result,
        "generation_time_seconds",
    )

    assert not item["comparable"]

    assert (
        "latency_conditions_unverified"
        in item["exclusion_reasons"]
    )


def test_valid_diagnostic_faithfulness():

    value, error = get_diagnostic_faithfulness(
        make_result(
            1,
            faithfulness=0.75,
        )
    )

    assert value == 0.75
    assert error is None


def test_missing_faithfulness_reliability():

    result = make_result(1)

    result.pop(
        "faithfulness_reliability"
    )

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == (
        "missing_faithfulness_reliability"
    )


@pytest.mark.parametrize(
    "status",
    [
        "requires_review",
        "evaluation_failed",
        "insufficient_evidence",
        "not_evaluated",
        "not_applicable",
        "unknown",
    ],
)
def test_unusable_faithfulness_status(status):

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["status"] = status

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == "faithfulness_not_usable"


def test_faithfulness_requires_review():

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["requires_review"] = True

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == "faithfulness_requires_review"


def test_faithfulness_not_usable_for_diagnosis():

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["usable_for_diagnosis"] = False

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == "faithfulness_not_usable"


def test_inconsistent_diagnostic_score():

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["diagnostic_score"] = 0.9

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == (
        "inconsistent_faithfulness_scores"
    )


def test_inconsistent_reliability_raw_score():

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["raw_score"] = 0.9

    value, error = get_diagnostic_faithfulness(
        result
    )

    assert value is None

    assert error == (
        "inconsistent_faithfulness_scores"
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        -1,
        1.5,
        float("nan"),
    ],
)
def test_invalid_diagnostic_score(value):

    result = make_result(1)

    result[
        "faithfulness_reliability"
    ]["diagnostic_score"] = value

    score, error = get_diagnostic_faithfulness(
        result
    )

    assert score is None

    assert error == "invalid_faithfulness_score"


def test_all_metrics_comparable():

    result = make_comparison()

    assert result["comparable_metric_count"] == 8

    assert result["improved_metric_count"] == 8

    assert result["excluded_metric_count"] == 0


def test_absolute_and_percentage_point_change():

    result = make_comparison()

    item = get_metric(
        result,
        "recall_at_k",
    )

    assert item["baseline_value"] == 0.5

    assert item["optimized_value"] == 0.8

    assert item["absolute_change"] == 0.3

    assert item["percentage_point_change"] == 30

    assert item["relative_change_percent"] == 60


def test_latency_change_has_no_percentage_points():

    result = make_comparison()

    item = get_metric(
        result,
        "generation_time_seconds",
    )

    assert item["absolute_change"] == -0.4

    assert item["percentage_point_change"] is None

    assert item["direction"] == "improved"


def test_missing_metric_value():

    optimized = make_result(101)

    optimized["metrics"]["recall_at_k"] = None

    result = make_comparison(
        optimized=optimized
    )

    item = get_metric(
        result,
        "recall_at_k",
    )

    assert not item["comparable"]

    assert item["absolute_change"] is None

    assert (
        "optimized:missing_metric_value"
        in item["exclusion_reasons"]
    )


def test_invalid_metric_value():

    baseline = make_result(1)

    baseline["metrics"]["recall_at_k"] = 1.5

    result = make_comparison(
        baseline=baseline
    )

    item = get_metric(
        result,
        "recall_at_k",
    )

    assert not item["comparable"]

    assert (
        "baseline:invalid_metric_value"
        in item["exclusion_reasons"]
    )


def test_reference_change_excludes_comparison():

    result = make_comparison(
        optimized_trace=make_trace(
            101,
            reference_answer="Different reference",
        )
    )

    assert not get_metric(
        result,
        "exact_match",
    )["comparable"]

    assert not get_metric(
        result,
        "semantic_similarity",
    )["comparable"]

    assert get_metric(
        result,
        "recall_at_k",
    )["comparable"]


def test_relevance_change_excludes_comparison():

    result = make_comparison(
        optimized_trace=make_trace(
            101,
            relevant_context_ids=["doc-2"],
        )
    )

    assert not get_metric(
        result,
        "recall_at_k",
    )["comparable"]

    assert get_metric(
        result,
        "exact_match",
    )["comparable"]


def test_zero_baseline_comparison():

    result = make_comparison(
        baseline=make_result(
            1,
            score=0,
        ),
        optimized=make_result(
            101,
            score=1,
        ),
    )

    item = get_metric(
        result,
        "recall_at_k",
    )

    assert item["comparable"]

    assert item["absolute_change"] == 1

    assert item["relative_change_percent"] is None

    assert item["direction"] == "improved"


def test_baseline_trace_identity_mismatch():

    with pytest.raises(
        ValueError,
        match="Baseline evaluation",
    ):

        make_comparison(
            baseline_trace=make_trace(999)
        )


def test_optimized_trace_identity_mismatch():

    with pytest.raises(
        ValueError,
        match="Optimized evaluation",
    ):

        make_comparison(
            optimized_trace=make_trace(999)
        )


def test_unknown_metric_rejected():

    with pytest.raises(
        ValueError,
        match="Unknown comparison metric",
    ):

        compare_metric_pair(
            "unknown_metric",
            {},
            {},
            {},
            {},
        )


def test_paired_aggregation_excludes_both_sides():

    pair_1 = make_comparison(
        baseline=make_result(
            1,
            faithfulness=0.5,
        ),
        optimized=make_result(
            101,
            faithfulness=1.0,
        ),
    )

    pair_2 = make_comparison(
        baseline=make_result(
            2,
            faithfulness=0.4,
        ),
        optimized=make_result(
            102,
            faithfulness=0.8,
        ),
    )

    unreliable = make_result(
        103,
        faithfulness=1.0,
    )

    unreliable[
        "faithfulness_reliability"
    ]["status"] = "requires_review"

    pair_3 = make_comparison(
        baseline=make_result(
            3,
            faithfulness=0.1,
        ),
        optimized=unreliable,
    )

    summary = summarize_metric_comparisons(
        [pair_1, pair_2, pair_3]
    )

    item = summary["metrics"][
        "faithfulness_score"
    ]

    assert item["baseline_mean"] == 0.45

    assert item["optimized_mean"] == 0.9

    assert item["absolute_change"] == 0.45

    assert item["comparable_pair_count"] == 2

    assert item["excluded_pair_count"] == 1

    assert item["comparison_coverage"] == 0.6667


def test_no_comparable_metric_values():

    result = make_comparison(
        optimized_config=make_config(
            metric_implementation_id=None
        ),
        latency_verified=False,
    )

    summary = summarize_metric_comparisons(
        [result]
    )

    assert summary["comparable_metric_count"] == 0

    assert len(
        summary["unavailable_metrics"]
    ) == 8

    for item in summary["metrics"].values():

        assert item["baseline_mean"] is None

        assert item["optimized_mean"] is None

        assert item["absolute_change"] is None

        assert item["comparison_coverage"] == 0


def test_empty_comparison_summary():

    summary = summarize_metric_comparisons([])

    assert summary["matched_pair_count"] == 0

    assert summary["comparable_metric_count"] == 0

    assert summary["fully_covered_metric_count"] == 0

    for item in summary["metrics"].values():

        assert item["comparison_coverage"] is None

        assert item["baseline_mean"] is None

        assert item["optimized_mean"] is None


def test_full_comparison_coverage():

    summary = summarize_metric_comparisons(
        [make_comparison()]
    )

    assert summary["comparable_metric_count"] == 8

    assert summary["fully_covered_metric_count"] == 8

    for item in summary["metrics"].values():

        assert item["comparison_coverage"] == 1


def test_mixed_directions():

    improved = make_comparison(
        baseline=make_result(1, score=0.2),
        optimized=make_result(101, score=0.8),
    )

    regressed = make_comparison(
        baseline=make_result(2, score=0.8),
        optimized=make_result(102, score=0.2),
    )

    unchanged = make_comparison(
        baseline=make_result(3, score=0.5),
        optimized=make_result(103, score=0.5),
    )

    summary = summarize_metric_comparisons(
        [improved, regressed, unchanged]
    )

    item = summary["metrics"]["recall_at_k"]

    assert item["improved_pair_count"] == 1

    assert item["regressed_pair_count"] == 1

    assert item["unchanged_pair_count"] == 1

    assert item["direction"] == "unchanged"


def test_exclusion_reason_aggregation():

    optimized = make_result(101)

    optimized["metrics"]["recall_at_k"] = None

    pair = make_comparison(
        optimized=optimized
    )

    summary = summarize_metric_comparisons(
        [pair]
    )

    reasons = summary["metrics"][
        "recall_at_k"
    ]["exclusion_reason_counts"]

    assert reasons[
        "optimized:missing_metric_value"
    ] == 1


def test_pair_metric_accounting():

    pair = make_comparison(
        latency_verified=False
    )

    assert (
        pair["improved_metric_count"]
        + pair["regressed_metric_count"]
        + pair["unchanged_metric_count"]
        + pair["excluded_metric_count"]
    ) == len(METRIC_NAMES)


def test_summary_metric_accounting():

    pairs = [
        make_comparison(),
        make_comparison(
            latency_verified=False
        ),
    ]

    summary = summarize_metric_comparisons(
        pairs
    )

    for item in summary["metrics"].values():

        assert (
            item["comparable_pair_count"]
            + item["excluded_pair_count"]
        ) == len(pairs)

        assert (
            item["improved_pair_count"]
            + item["regressed_pair_count"]
            + item["unchanged_pair_count"]
        ) == item["comparable_pair_count"]


def test_input_results_not_modified():

    baseline = make_result(1)

    optimized = make_result(101)

    before = deepcopy(baseline)

    after = deepcopy(optimized)

    make_comparison(
        baseline=baseline,
        optimized=optimized,
    )

    assert baseline == before

    assert optimized == after


def test_repeatable_comparison():

    first = make_comparison()

    second = make_comparison()

    assert first == second


def test_repeatable_summary():

    pairs = [make_comparison()]

    first = summarize_metric_comparisons(
        pairs
    )

    second = summarize_metric_comparisons(
        pairs
    )

    assert first == second
