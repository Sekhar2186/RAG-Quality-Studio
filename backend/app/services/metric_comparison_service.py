
from collections import Counter
from math import isfinite
from statistics import mean
from typing import Any

from app.services.comparison_eligibility_service import (
    METRIC_NAMES,
)


RETRIEVAL_METRICS = (
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
)

LATENCY_METRIC = "generation_time_seconds"

EPSILON = 1e-9


def valid_metric_value(
    metric: str,
    value: Any,
) -> bool:

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    try:

        if not isfinite(value):
            return False

    except OverflowError:

        return False

    if metric == LATENCY_METRIC:

        return value >= 0

    return 0 <= value <= 1


def valid_top_k(value: Any) -> bool:

    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 1
    )


def same_verified_identifier(
    baseline: Any,
    optimized: Any,
) -> bool:

    return (
        isinstance(baseline, str)
        and isinstance(optimized, str)
        and bool(baseline.strip())
        and baseline == optimized
    )


def assess_configuration_compatibility(
    baseline_config: dict,
    optimized_config: dict,
    latency_conditions_verified: bool = False,
) -> dict:

    if not isinstance(baseline_config, dict):

        raise ValueError(
            "Baseline configuration must be an object"
        )

    if not isinstance(optimized_config, dict):

        raise ValueError(
            "Optimized configuration must be an object"
        )

    baseline_k = baseline_config.get("k")

    optimized_k = optimized_config.get("k")

    same_k = (
        valid_top_k(baseline_k)
        and valid_top_k(optimized_k)
        and baseline_k == optimized_k
    )

    same_semantic_evaluator = (
        baseline_config.get("include_semantic") is True
        and optimized_config.get("include_semantic") is True
        and same_verified_identifier(
            baseline_config.get("semantic_evaluator_id"),
            optimized_config.get("semantic_evaluator_id"),
        )
    )

    same_faithfulness_evaluator = (
        baseline_config.get("include_faithfulness") is True
        and optimized_config.get("include_faithfulness") is True
        and same_verified_identifier(
            baseline_config.get(
                "faithfulness_evaluator_id"
            ),
            optimized_config.get(
                "faithfulness_evaluator_id"
            ),
        )
    )

    same_metric_implementation = (
        same_verified_identifier(
            baseline_config.get(
                "metric_implementation_id"
            ),
            optimized_config.get(
                "metric_implementation_id"
            ),
        )
    )

    has_evaluator_version = (
        baseline_config.get("evaluator_version") is not None
        or optimized_config.get("evaluator_version") is not None
    )

    same_evaluator_version = (
        True
        if not has_evaluator_version
        else same_verified_identifier(
            baseline_config.get("evaluator_version"),
            optimized_config.get("evaluator_version"),
        )
    )

    metric_reasons = {}

    for metric in METRIC_NAMES:

        reasons = []

        if metric != LATENCY_METRIC:

            if not same_metric_implementation:

                reasons.append(
                    "metric_implementation_unverified"
                )

            if not same_evaluator_version:

                reasons.append(
                    "incompatible_evaluator_version"
                )

        if metric in RETRIEVAL_METRICS:

            if not same_k:

                reasons.append(
                    "incompatible_evaluation_top_k"
                )

        if metric == "semantic_similarity":

            if not same_semantic_evaluator:

                reasons.append(
                    "semantic_evaluator_incompatible"
                    "_or_unverified"
                )

        if metric == "faithfulness_score":

            if not same_faithfulness_evaluator:

                reasons.append(
                    "faithfulness_evaluator_incompatible"
                    "_or_unverified"
                )

        if metric == LATENCY_METRIC:

            if latency_conditions_verified is not True:

                reasons.append(
                    "latency_conditions_unverified"
                )

        metric_reasons[metric] = reasons

    return {
        "same_evaluation_top_k": same_k,
        "same_metric_implementation": (
            same_metric_implementation
        ),
        "same_evaluator_version": (
            same_evaluator_version
        ),
        "same_semantic_evaluator": (
            same_semantic_evaluator
        ),
        "same_faithfulness_evaluator": (
            same_faithfulness_evaluator
        ),
        "latency_conditions_verified": (
            latency_conditions_verified is True
        ),
        "metric_compatibility": {
            metric: {
                "compatible": not reasons,
                "reasons": reasons,
            }
            for metric, reasons
            in metric_reasons.items()
        },
    }


def get_diagnostic_faithfulness(
    result: dict,
) -> tuple[float | None, str | None]:

    metrics = result.get("metrics") or {}

    raw_score = metrics.get(
        "faithfulness_score"
    )

    reliability = result.get(
        "faithfulness_reliability"
    )

    if not isinstance(reliability, dict):

        return None, "missing_faithfulness_reliability"

    if reliability.get("status") != "provisional":

        return None, "faithfulness_not_usable"

    if reliability.get(
        "usable_for_diagnosis"
    ) is not True:

        return None, "faithfulness_not_usable"

    if reliability.get(
        "requires_review"
    ) is not False:

        return None, "faithfulness_requires_review"

    diagnostic_score = reliability.get(
        "diagnostic_score"
    )

    reliability_raw = reliability.get(
        "raw_score"
    )

    values = (
        raw_score,
        diagnostic_score,
        reliability_raw,
    )

    if not all(
        valid_metric_value(
            "faithfulness_score",
            value,
        )
        for value in values
    ):

        return None, "invalid_faithfulness_score"

    if not (
        raw_score
        == diagnostic_score
        == reliability_raw
    ):

        return None, "inconsistent_faithfulness_scores"

    return float(diagnostic_score), None


def extract_comparison_value(
    result: dict,
    metric: str,
) -> tuple[float | None, str | None]:

    if metric == "faithfulness_score":

        return get_diagnostic_faithfulness(
            result
        )

    metrics = result.get("metrics") or {}

    value = metrics.get(metric)

    if value is None:

        return None, "missing_metric_value"

    if not valid_metric_value(
        metric,
        value,
    ):

        return None, "invalid_metric_value"

    return float(value), None


def classify_change(
    metric: str,
    baseline: float,
    optimized: float,
) -> str:

    difference = optimized - baseline

    if abs(difference) <= EPSILON:

        return "unchanged"

    if metric == LATENCY_METRIC:

        return (
            "improved"
            if difference < 0
            else "regressed"
        )

    return (
        "improved"
        if difference > 0
        else "regressed"
    )


def calculate_relative_change(
    baseline: float,
    optimized: float,
) -> float | None:

    if baseline == 0:

        return None

    try:

        relative = (
            (optimized - baseline)
            / baseline
        ) * 100

    except OverflowError:

        return None

    if not isfinite(relative):

        return None

    return round(relative, 4)


def compare_metric_pair(
    metric: str,
    baseline_result: dict,
    optimized_result: dict,
    eligibility: dict,
    configuration: dict,
) -> dict:

    if metric not in METRIC_NAMES:

        raise ValueError(
            f"Unknown comparison metric: {metric}"
        )

    input_status = eligibility[
        "metric_eligibility"
    ][metric]

    config_status = configuration[
        "metric_compatibility"
    ][metric]

    before, before_error = (
        extract_comparison_value(
            baseline_result,
            metric,
        )
    )

    after, after_error = (
        extract_comparison_value(
            optimized_result,
            metric,
        )
    )

    reasons = []

    if not input_status["eligible"]:

        reasons.extend(
            input_status["reasons"]
        )

    if not config_status["compatible"]:

        reasons.extend(
            config_status["reasons"]
        )

    if before_error:

        reasons.append(
            f"baseline:{before_error}"
        )

    if after_error:

        reasons.append(
            f"optimized:{after_error}"
        )

    reasons = list(
        dict.fromkeys(reasons)
    )

    result = {
        "metric": metric,
        "comparable": not reasons,
        "baseline_value": before,
        "optimized_value": after,
        "absolute_change": None,
        "relative_change_percent": None,
        "percentage_point_change": None,
        "direction": "not_comparable",
        "exclusion_reasons": reasons,
    }

    if reasons:

        return result

    difference = after - before

    result["absolute_change"] = round(
        difference,
        4,
    )

    result["relative_change_percent"] = (
        calculate_relative_change(
            before,
            after,
        )
    )

    if metric != LATENCY_METRIC:

        result["percentage_point_change"] = round(
            difference * 100,
            4,
        )

    result["direction"] = classify_change(
        metric,
        before,
        after,
    )

    return result


def compare_evaluated_pair(
    baseline_result: dict,
    optimized_result: dict,
    eligibility: dict,
    configuration: dict,
) -> dict:

    baseline_id = baseline_result.get(
        "trace_id"
    )

    optimized_id = optimized_result.get(
        "trace_id"
    )

    if baseline_id != eligibility[
        "baseline_trace_id"
    ]:

        raise ValueError(
            "Baseline evaluation does not match "
            "the eligibility assessment"
        )

    if optimized_id != eligibility[
        "optimized_trace_id"
    ]:

        raise ValueError(
            "Optimized evaluation does not match "
            "the eligibility assessment"
        )

    comparisons = {
        metric: compare_metric_pair(
            metric=metric,
            baseline_result=baseline_result,
            optimized_result=optimized_result,
            eligibility=eligibility,
            configuration=configuration,
        )
        for metric in METRIC_NAMES
    }

    directions = Counter(
        item["direction"]
        for item in comparisons.values()
    )

    return {
        "baseline_trace_id": baseline_id,
        "optimized_trace_id": optimized_id,
        "question": eligibility["question"],
        "comparable_metric_count": sum(
            item["comparable"]
            for item in comparisons.values()
        ),
        "improved_metric_count": (
            directions["improved"]
        ),
        "regressed_metric_count": (
            directions["regressed"]
        ),
        "unchanged_metric_count": (
            directions["unchanged"]
        ),
        "excluded_metric_count": (
            directions["not_comparable"]
        ),
        "metric_comparisons": comparisons,
    }


def summarize_metric_comparisons(
    pair_comparisons: list[dict],
) -> dict:

    total_count = len(pair_comparisons)

    summary = {}

    for metric in METRIC_NAMES:

        all_items = [
            pair["metric_comparisons"][metric]
            for pair in pair_comparisons
        ]

        comparable = [
            item
            for item in all_items
            if item["comparable"]
        ]

        comparable_count = len(comparable)

        exclusion_reasons = Counter()

        for item in all_items:

            if not item["comparable"]:

                exclusion_reasons.update(
                    set(item["exclusion_reasons"])
                )

        directions = Counter(
            item["direction"]
            for item in comparable
        )

        item_summary = {
            "baseline_mean": None,
            "optimized_mean": None,
            "absolute_change": None,
            "relative_change_percent": None,
            "percentage_point_change": None,
            "direction": "not_comparable",
            "comparable_pair_count": (
                comparable_count
            ),
            "excluded_pair_count": (
                total_count - comparable_count
            ),
            "total_matched_pair_count": (
                total_count
            ),
            "comparison_coverage": (
                round(
                    comparable_count / total_count,
                    4,
                )
                if total_count
                else None
            ),
            "improved_pair_count": (
                directions["improved"]
            ),
            "regressed_pair_count": (
                directions["regressed"]
            ),
            "unchanged_pair_count": (
                directions["unchanged"]
            ),
            "exclusion_reason_counts": dict(
                sorted(
                    exclusion_reasons.items()
                )
            ),
        }

        if comparable:

            baseline_mean = mean(
                item["baseline_value"]
                for item in comparable
            )

            optimized_mean = mean(
                item["optimized_value"]
                for item in comparable
            )

            difference = (
                optimized_mean - baseline_mean
            )

            item_summary.update(
                {
                    "baseline_mean": round(
                        baseline_mean,
                        4,
                    ),
                    "optimized_mean": round(
                        optimized_mean,
                        4,
                    ),
                    "absolute_change": round(
                        difference,
                        4,
                    ),
                    "relative_change_percent": (
                        calculate_relative_change(
                            baseline_mean,
                            optimized_mean,
                        )
                    ),
                    "direction": classify_change(
                        metric,
                        baseline_mean,
                        optimized_mean,
                    ),
                }
            )

            if metric != LATENCY_METRIC:

                item_summary[
                    "percentage_point_change"
                ] = round(
                    difference * 100,
                    4,
                )

        summary[metric] = item_summary

    return {
        "method": "paired_metric_comparison",
        "matched_pair_count": total_count,
        "comparable_metric_count": sum(
            item["comparable_pair_count"] > 0
            for item in summary.values()
        ),
        "fully_covered_metric_count": sum(
            total_count > 0
            and item["comparable_pair_count"]
            == total_count
            for item in summary.values()
        ),
        "improved_metrics": [
            metric
            for metric, item in summary.items()
            if item["direction"] == "improved"
        ],
        "regressed_metrics": [
            metric
            for metric, item in summary.items()
            if item["direction"] == "regressed"
        ],
        "unchanged_metrics": [
            metric
            for metric, item in summary.items()
            if item["direction"] == "unchanged"
        ],
        "unavailable_metrics": [
            metric
            for metric, item in summary.items()
            if item["direction"] == "not_comparable"
        ],
        "metrics": summary,
        "limitations": [
            (
                "Each metric uses only question pairs "
                "eligible on both sides."
            ),
            (
                "Different metrics may have different "
                "comparison coverage."
            ),
            (
                "Faithfulness comparisons use provisional "
                "diagnostic scores, not verified ground truth."
            ),
            (
                "Configuration identifiers must accurately "
                "represent evaluator implementations."
            ),
            (
                "Observed changes do not establish "
                "statistical significance or causation."
            ),
            (
                "Comparison coverage is relative to "
                "matched traces, not the entire benchmark."
            ),
            (
                "Latency comparability depends on the "
                "accuracy of the supplied confirmation."
            ),
        ],
    }
