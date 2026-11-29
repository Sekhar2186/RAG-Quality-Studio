
from __future__ import annotations

from collections import defaultdict
from typing import Any


METRICS = (
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "exact_match",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
)

WEIGHTS = {
    "recall_at_k": 0.20,
    "precision_at_k": 0.10,
    "reciprocal_rank": 0.10,
    "semantic_similarity": 0.25,
    "faithfulness_score": 0.35,
}


def _valid_score(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None

    if not isinstance(value, (int, float)):
        return None

    score = float(value)

    if not 0.0 <= score <= 1.0:
        return None

    return score


def calculate_quality_score(
    summary: dict[str, Any],
) -> dict[str, Any]:
    """
    Calculate a weighted score from available metrics.

    The result includes metric coverage so that
    incomplete evaluations are not silently treated
    as fully comparable.
    """

    weighted_total = 0.0
    available_weight = 0.0
    available_metrics = []
    missing_metrics = []

    for metric, weight in WEIGHTS.items():
        value = _valid_score(summary.get(metric))

        if value is None:
            missing_metrics.append(metric)
            continue

        available_metrics.append(metric)
        weighted_total += value * weight
        available_weight += weight

    if available_weight == 0:
        return {
            "quality_score": None,
            "metric_coverage": 0.0,
            "available_metrics": [],
            "missing_metrics": missing_metrics,
        }

    return {
        "quality_score": round(
            weighted_total / available_weight,
            4,
        ),
        "metric_coverage": round(
            available_weight / sum(WEIGHTS.values()),
            4,
        ),
        "available_metrics": available_metrics,
        "missing_metrics": missing_metrics,
    }


def _get_field(
    item: Any,
    field: str,
    default: Any = None,
) -> Any:
    if isinstance(item, dict):
        return item.get(field, default)

    return getattr(item, field, default)


def compare_live_runs(
    runs: list[Any],
) -> dict[str, Any]:
    """
    Compare saved live evaluation runs.

    Only runs from the same dataset are accepted.

    A recommendation is made only when all runs
    have complete scoring metrics and compatible
    benchmark conditions.
    """

    if not runs:
        raise ValueError(
            "At least one evaluation run is required."
        )

    dataset_ids = {
        _get_field(run, "dataset_id")
        for run in runs
    }

    if len(dataset_ids) != 1:
        raise ValueError(
            "All runs must use the same benchmark dataset."
        )

    comparison = []

    for run in runs:
        summary = _get_field(run, "summary", {}) or {}

        if not isinstance(summary, dict):
            raise ValueError(
                "Evaluation summary must be an object."
            )

        scoring = calculate_quality_score(summary)

        comparison.append(
            {
                "run_id": _get_field(run, "id"),
                "dataset_id": _get_field(
                    run, "dataset_id"
                ),
                "project_id": _get_field(
                    run, "project_id"
                ),
                "model": _get_field(run, "model"),
                "k": _get_field(run, "k"),
                "example_count": _get_field(
                    run, "example_count"
                ),
                "metrics": {
                    metric: _valid_score(
                        summary.get(metric)
                    )
                    for metric in METRICS
                },
                **scoring,
            }
        )

    comparison.sort(
        key=lambda item: (
            item["k"],
            item["run_id"],
        )
    )

    models = {
        item["model"]
        for item in comparison
    }

    counts = {
        item["example_count"]
        for item in comparison
    }

    projects = {
        item["project_id"]
        for item in comparison
    }

    complete_metrics = all(
        item["metric_coverage"] == 1.0
        for item in comparison
    )

    comparable = (
        len(models) == 1
        and len(counts) == 1
        and len(projects) == 1
        and complete_metrics
    )

    warnings = []

    if len(models) != 1:
        warnings.append(
            "Runs use different generation models."
        )

    if len(counts) != 1:
        warnings.append(
            "Runs contain different question counts."
        )

    if len(projects) != 1:
        warnings.append(
            "Runs belong to different projects."
        )

    if not complete_metrics:
        warnings.append(
            "Some runs have missing advanced metrics."
        )

    # Current saved runs do not contain immutable
    # snapshots of documents or relevance labels.
    # Therefore, identical dataset IDs alone cannot
    # guarantee an equivalent evaluation environment.
    warnings.append(
        "Document versions and relevance-label "
        "snapshots are not verified."
    )

    ranked = sorted(
        comparison,
        key=lambda item: (
            -(
                item["quality_score"]
                if item["quality_score"] is not None
                else -1
            ),
            item["k"],
            item["run_id"],
        ),
    )

    # Do not make a definitive recommendation when
    # important benchmark conditions are unverified.
    recommended = None

    if comparable:
        candidate = ranked[0]

        recommended = {
            "run_id": candidate["run_id"],
            "k": candidate["k"],
            "quality_score": candidate[
                "quality_score"
            ],
            "status": "provisional",
            "reason": (
                "Highest weighted score among runs "
                "with complete metrics. Document and "
                "label snapshots remain unverified."
            ),
        }

    return {
        "dataset_id": next(iter(dataset_ids)),
        "run_count": len(comparison),
        "comparable": comparable,
        "weights": WEIGHTS,
        "runs": comparison,
        "recommendation": recommended,
        "warnings": warnings,
    }


def group_runs_by_top_k(
    runs: list[Any],
) -> dict[int, list[Any]]:
    """
    Group saved evaluation runs by retrieval Top-K.
    """

    groups = defaultdict(list)

    for run in runs:
        k = _get_field(run, "k")

        if not isinstance(k, int) or k < 1:
            raise ValueError(
                "Each run must have a valid Top-K value."
            )

        groups[k].append(run)

    return dict(sorted(groups.items()))
