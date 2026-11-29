from math import isfinite
from statistics import mean

from app.schemas.readiness import (
    ReadinessPolicy,
    MetricRequirement,
)


LATENCY_METRIC = "generation_time_seconds"


def valid_metric_value(metric, value):

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
    ):
        return False

    if metric == LATENCY_METRIC:
        return value >= 0

    return 0 <= value <= 1


def extract_readiness_value(result, metric):

    metrics = result.get("metrics") or {}

    value = metrics.get(metric)

    if not valid_metric_value(metric, value):
        return None

    if metric != "faithfulness_score":
        return float(value)

    reliability = result.get(
        "faithfulness_reliability"
    )

    if not isinstance(reliability, dict):
        return None

    if reliability.get("status") != "provisional":
        return None

    if reliability.get("usable_for_diagnosis") is not True:
        return None

    if reliability.get("requires_review") is not False:
        return None

    diagnostic = reliability.get(
        "diagnostic_score"
    )

    raw = reliability.get("raw_score")

    if not valid_metric_value(metric, diagnostic):
        return None

    if not valid_metric_value(metric, raw):
        return None

    if diagnostic != value or raw != value:
        return None

    return float(diagnostic)


def evaluate_quality_gate(
    results: list[dict],
    requirement: MetricRequirement,
):

    metric = requirement.metric

    values = []

    unavailable_trace_ids = []

    below_threshold_trace_ids = []

    lower_is_better = metric == LATENCY_METRIC

    for result in results:

        value = extract_readiness_value(
            result,
            metric,
        )

        if value is None:

            unavailable_trace_ids.append(
                result["trace_id"]
            )

            continue

        values.append(value)

        meets_threshold = (
            value <= requirement.threshold
            if lower_is_better
            else value >= requirement.threshold
        )

        if not meets_threshold:

            below_threshold_trace_ids.append(
                result["trace_id"]
            )

    total = len(results)

    evaluated_count = len(values)

    coverage = (
        evaluated_count / total
        if total
        else 0.0
    )

    actual_mean = (
        mean(values)
        if values
        else None
    )

    coverage_sufficient = (
        evaluated_count > 0
        and coverage >= requirement.minimum_coverage
    )

    threshold_satisfied = None

    if actual_mean is not None:

        threshold_satisfied = (
            actual_mean <= requirement.threshold
            if lower_is_better
            else actual_mean >= requirement.threshold
        )

    if not coverage_sufficient:

        status = "insufficient_evidence"

    elif not threshold_satisfied:

        status = "failed"

    else:

        status = "passed"

    return {
        "metric": metric,
        "status": status,
        "mandatory": requirement.mandatory,
        "threshold": requirement.threshold,
        "direction": (
            "lower_is_better"
            if lower_is_better
            else "higher_is_better"
        ),
        "actual_mean": (
            round(actual_mean, 6)
            if actual_mean is not None
            else None
        ),
        "minimum_coverage": (
            requirement.minimum_coverage
        ),
        "coverage": round(coverage, 6),
        "coverage_sufficient": coverage_sufficient,
        "threshold_satisfied": threshold_satisfied,
        "evaluated_count": evaluated_count,
        "total_count": total,
        "unavailable_count": len(
            unavailable_trace_ids
        ),
        "unavailable_trace_ids": (
            unavailable_trace_ids
        ),
        "below_threshold_trace_count": len(
            below_threshold_trace_ids
        ),
        "below_threshold_trace_ids": (
            below_threshold_trace_ids
        ),
        "limitations": [
            "Aggregate thresholds can conceal individual failures.",
            "Missing metric values are excluded, not treated as zero.",
            "Faithfulness uses reliability-gated provisional scores.",
            "Latency reflects imported trace measurements.",
        ],
    }


def evaluate_quality_gates(
    results: list[dict],
    policy: ReadinessPolicy,
):

    gates = [
        evaluate_quality_gate(
            results,
            requirement,
        )
        for requirement in policy.metric_requirements
    ]

    mandatory_gates = [
        gate
        for gate in gates
        if gate["mandatory"]
    ]

    failed = [
        gate["metric"]
        for gate in mandatory_gates
        if gate["status"] == "failed"
    ]

    insufficient = [
        gate["metric"]
        for gate in mandatory_gates
        if gate["status"] == "insufficient_evidence"
    ]

    optional_warnings = [
        gate["metric"]
        for gate in gates
        if not gate["mandatory"]
        and gate["status"] != "passed"
    ]

    return {
        "method": "policy_driven_quality_gates",
        "gate_count": len(gates),
        "mandatory_gate_count": len(
            mandatory_gates
        ),
        "passed_gate_count": sum(
            gate["status"] == "passed"
            for gate in gates
        ),
        "failed_gate_count": sum(
            gate["status"] == "failed"
            for gate in gates
        ),
        "insufficient_gate_count": sum(
            gate["status"] == "insufficient_evidence"
            for gate in gates
        ),
        "all_mandatory_gates_passed": all(
            gate["status"] == "passed"
            for gate in mandatory_gates
        ),
        "failed_mandatory_metrics": failed,
        "insufficient_mandatory_metrics": insufficient,
        "optional_metric_warnings": optional_warnings,
        "gates": gates,
    }