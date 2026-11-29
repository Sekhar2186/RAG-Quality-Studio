
from copy import deepcopy

import pytest

from app.services.external_evaluation_service import (
    summarize_faithfulness_reliability,
)


def create_result(
    score=None,
    status="provisional",
    usable=True,
    review=False,
):
    return {
        "metrics": {
            "faithfulness_score": score,
        },
        "faithfulness_reliability": {
            "status": status,
            "raw_score": score,
            "diagnostic_score": score if usable else None,
            "usable_for_diagnosis": usable,
            "requires_review": review,
        },
    }


def test_single_provisional_score():
    summary = summarize_faithfulness_reliability([
        create_result(0.5)
    ])

    assert summary["raw_mean"] == 0.5
    assert summary["diagnostic_mean"] == 0.5
    assert summary["total_count"] == 1
    assert summary["raw_evaluated_count"] == 1
    assert summary["diagnostic_evaluated_count"] == 1
    assert summary["diagnostic_coverage"] == 1.0


def test_mixed_reliability_scores():
    results = [
        create_result(1.0),
        create_result(0.8),
        create_result(
            0.0,
            status="requires_review",
            usable=False,
            review=True,
        ),
        create_result(0.9),
        create_result(
            0.2,
            status="requires_review",
            usable=False,
            review=True,
        ),
    ]

    summary = summarize_faithfulness_reliability(results)

    assert summary["raw_mean"] == 0.58
    assert summary["diagnostic_mean"] == 0.9
    assert summary["total_count"] == 5
    assert summary["raw_evaluated_count"] == 5
    assert summary["diagnostic_evaluated_count"] == 3
    assert summary["excluded_score_count"] == 2
    assert summary["requires_review_count"] == 2
    assert summary["raw_coverage"] == 1.0
    assert summary["diagnostic_coverage"] == 0.6
    assert summary["review_rate"] == 0.4


def test_all_scores_excluded():
    results = [
        create_result(
            0.2,
            status="requires_review",
            usable=False,
            review=True,
        ),
        create_result(
            0.8,
            status="requires_review",
            usable=False,
            review=True,
        ),
    ]

    summary = summarize_faithfulness_reliability(results)

    assert summary["raw_mean"] == 0.5
    assert summary["diagnostic_mean"] is None
    assert summary["excluded_score_count"] == 2
    assert summary["diagnostic_coverage"] == 0.0
    assert summary["review_rate"] == 1.0


def test_empty_results():
    summary = summarize_faithfulness_reliability([])

    assert summary["total_count"] == 0
    assert summary["raw_mean"] is None
    assert summary["diagnostic_mean"] is None
    assert summary["raw_coverage"] is None
    assert summary["diagnostic_coverage"] is None
    assert summary["review_rate"] is None


def test_zero_is_valid_score():
    summary = summarize_faithfulness_reliability([
        create_result(0.0)
    ])

    assert summary["raw_mean"] == 0.0
    assert summary["diagnostic_mean"] == 0.0
    assert summary["diagnostic_evaluated_count"] == 1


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
def test_unavailable_scores(status):
    summary = summarize_faithfulness_reliability([
        create_result(
            None,
            status=status,
            usable=False,
            review=status in (
                "requires_review",
                "evaluation_failed",
            ),
        )
    ])

    assert summary["raw_mean"] is None
    assert summary["diagnostic_mean"] is None
    assert summary["raw_evaluated_count"] == 0
    assert summary["diagnostic_evaluated_count"] == 0
    assert summary["excluded_score_count"] == 0
    assert summary["status_counts"][status] == 1


@pytest.mark.parametrize(
    "score",
    [
        -0.1,
        1.1,
        True,
        False,
        "0.5",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_raw_scores(score):
    summary = summarize_faithfulness_reliability([
        create_result(score)
    ])

    assert summary["invalid_raw_score_count"] == 1
    assert summary["raw_mean"] is None
    assert summary["diagnostic_mean"] is None
    assert summary["raw_evaluated_count"] == 0


def test_missing_reliability_metadata():
    result = {
        "metrics": {
            "faithfulness_score": 0.7,
        }
    }

    summary = summarize_faithfulness_reliability([
        result
    ])

    assert summary["raw_mean"] == 0.7
    assert summary["diagnostic_mean"] is None
    assert summary["missing_reliability_count"] == 1
    assert summary["excluded_score_count"] == 1
    assert summary["status_counts"]["unknown"] == 1


def test_unknown_reliability_status():
    summary = summarize_faithfulness_reliability([
        create_result(
            0.8,
            status="unexpected_status",
        )
    ])

    assert summary["raw_mean"] == 0.8
    assert summary["diagnostic_mean"] is None
    assert summary["status_counts"]["unknown"] == 1
    assert summary["excluded_score_count"] == 1


def test_mismatched_diagnostic_score():
    result = create_result(0.8)

    result["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.3

    summary = summarize_faithfulness_reliability([
        result
    ])

    assert summary["raw_mean"] == 0.8
    assert summary["diagnostic_mean"] is None
    assert summary["excluded_score_count"] == 1


def test_mismatched_reliability_raw_score():
    result = create_result(0.8)

    result["faithfulness_reliability"][
        "raw_score"
    ] = 0.2

    summary = summarize_faithfulness_reliability([
        result
    ])

    assert summary["raw_mean"] == 0.8
    assert summary["diagnostic_mean"] is None
    assert summary["excluded_score_count"] == 1


def test_review_flag_overrides_usable_flag():
    result = create_result(
        0.8,
        usable=True,
        review=True,
    )

    summary = summarize_faithfulness_reliability([
        result
    ])

    assert summary["diagnostic_mean"] is None
    assert summary["requires_review_count"] == 1
    assert summary["excluded_score_count"] == 1


def test_missing_scores_do_not_reduce_mean():
    results = [
        create_result(0.8),
        create_result(
            None,
            status="not_evaluated",
            usable=False,
        ),
        create_result(
            None,
            status="insufficient_evidence",
            usable=False,
        ),
    ]

    summary = summarize_faithfulness_reliability(results)

    assert summary["raw_mean"] == 0.8
    assert summary["diagnostic_mean"] == 0.8
    assert summary["raw_coverage"] == 0.3333
    assert summary["diagnostic_coverage"] == 0.3333


def test_status_counts_match_total():
    results = [
        create_result(0.8),
        create_result(
            0.2,
            status="requires_review",
            usable=False,
            review=True,
        ),
        create_result(
            None,
            status="not_evaluated",
            usable=False,
        ),
        {
            "metrics": {
                "faithfulness_score": None,
            }
        },
    ]

    summary = summarize_faithfulness_reliability(results)

    assert sum(
        summary["status_counts"].values()
    ) == summary["total_count"]


def test_exclusion_count_consistency():
    results = [
        create_result(1.0),
        create_result(0.8),
        create_result(
            0.2,
            status="requires_review",
            usable=False,
            review=True,
        ),
    ]

    summary = summarize_faithfulness_reliability(results)

    assert summary["raw_evaluated_count"] == (
        summary["diagnostic_evaluated_count"]
        + summary["excluded_score_count"]
    )


def test_original_results_not_modified():
    results = [
        create_result(0.8),
        create_result(
            0.2,
            status="requires_review",
            usable=False,
            review=True,
        ),
    ]

    original = deepcopy(results)

    summarize_faithfulness_reliability(results)

    assert results == original


def test_deterministic_summary():
    results = [
        create_result(0.8),
        create_result(0.9),
    ]

    first = summarize_faithfulness_reliability(results)
    second = summarize_faithfulness_reliability(results)

    assert first == second


def test_mean_rounding():
    results = [
        create_result(0.1),
        create_result(0.2),
        create_result(0.4),
    ]

    summary = summarize_faithfulness_reliability(results)

    assert summary["raw_mean"] == 0.2333
    assert summary["diagnostic_mean"] == 0.2333


def test_limitations_present():
    summary = summarize_faithfulness_reliability([
        create_result(1.0)
    ])

    assert summary["limitations"]

    assert (
        "This summary does not establish deployment readiness."
        in summary["limitations"]
    )
