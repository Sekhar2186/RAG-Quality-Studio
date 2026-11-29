
import pytest

from app.services.optimization_service import (
    calculate_quality_score,
    compare_live_runs,
    group_runs_by_top_k,
)


def make_run(
    run_id,
    k,
    semantic=0.8,
    faithfulness=1.0,
    recall=1.0,
    precision=0.5,
    mrr=1.0,
    dataset_id=1,
):
    return {
        "id": run_id,
        "dataset_id": dataset_id,
        "project_id": 1,
        "model": "qwen2.5:1.5b",
        "k": k,
        "example_count": 3,
        "summary": {
            "precision_at_k": precision,
            "recall_at_k": recall,
            "reciprocal_rank": mrr,
            "exact_match": 0.0,
            "citation_validity": 1.0,
            "semantic_similarity": semantic,
            "faithfulness_score": faithfulness,
        },
    }


def test_quality_score_complete():
    result = calculate_quality_score(
        make_run(1, 3)["summary"]
    )

    assert result["quality_score"] is not None
    assert result["metric_coverage"] == 1.0
    assert result["missing_metrics"] == []


def test_quality_score_missing_metrics():
    result = calculate_quality_score(
        {"semantic_similarity": 0.8}
    )

    assert result["quality_score"] == 0.8
    assert result["metric_coverage"] == 0.25
    assert "faithfulness_score" in result[
        "missing_metrics"
    ]


def test_quality_score_empty():
    result = calculate_quality_score({})

    assert result["quality_score"] is None
    assert result["metric_coverage"] == 0.0


def test_compare_runs():
    runs = [
        make_run(1, 1, semantic=0.7),
        make_run(2, 3, semantic=0.9),
        make_run(3, 5, semantic=0.8),
    ]

    result = compare_live_runs(runs)

    assert result["run_count"] == 3
    assert result["comparable"] is True
    assert result["recommendation"]["k"] == 3
    assert result["recommendation"][
        "status"
    ] == "provisional"


def test_different_datasets_rejected():
    runs = [
        make_run(1, 1, dataset_id=1),
        make_run(2, 3, dataset_id=2),
    ]

    with pytest.raises(ValueError):
        compare_live_runs(runs)


def test_incomplete_metrics_no_recommendation():
    runs = [
        make_run(1, 1),
        make_run(
            2,
            3,
            semantic=None,
            faithfulness=None,
        ),
    ]

    result = compare_live_runs(runs)

    assert result["comparable"] is False
    assert result["recommendation"] is None


def test_group_runs():
    runs = [
        make_run(1, 3),
        make_run(2, 1),
        make_run(3, 3),
    ]

    grouped = group_runs_by_top_k(runs)

    assert list(grouped.keys()) == [1, 3]
    assert len(grouped[3]) == 2


def test_empty_comparison_rejected():
    with pytest.raises(ValueError):
        compare_live_runs([])
