
from collections import Counter
from math import isfinite
from copy import deepcopy

from app.services.metric_comparison_service import (
    valid_metric_value,
)


HIGHER_IS_BETTER = {
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "exact_match",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
}

LOWER_IS_BETTER = {
    "contradicted_claims",
    "evaluation_error_count",
    "generation_time_seconds",
}

MANUAL_METRICS = {
    "manual_answer_review",
    "manual_extraction_review",
    "manual_evaluator_review",
    "evaluation_coverage",
}

VALIDATION_STATUSES = (
    "target_achieved",
    "partially_achieved",
    "no_improvement",
    "regressed",
    "already_satisfied",
    "indeterminate",
    "manual_review_required",
)

RUN_PLAN_SECTIONS = (
    "rag_improvements",
    "evaluator_improvements",
    "evaluation_improvements",
)

EPSILON = 1e-9


def is_valid_trace_id(value):

    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value > 0
    )


def is_valid_count(value):

    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 0
    )


def is_valid_validation_value(metric, value):

    if metric in (
        "contradicted_claims",
        "evaluation_error_count",
    ):

        return is_valid_count(value)

    if (
        metric in HIGHER_IS_BETTER
        or metric == "generation_time_seconds"
    ):

        return valid_metric_value(
            metric,
            value,
        )

    return False


def get_validation_direction(metric):

    if metric in HIGHER_IS_BETTER:

        return "higher_is_better"

    if metric in LOWER_IS_BETTER:

        return "lower_is_better"

    if metric in MANUAL_METRICS:

        return "manual"

    return None


def values_equal(first, second):

    if (
        isinstance(first, bool)
        or isinstance(second, bool)
    ):

        return False

    if not isinstance(first, (int, float)):

        return False

    if not isinstance(second, (int, float)):

        return False

    try:

        return (
            isfinite(first)
            and isfinite(second)
            and abs(first - second) <= EPSILON
        )

    except (OverflowError, TypeError):

        return False


def target_satisfied(
    value,
    target,
    direction,
):

    if direction == "higher_is_better":

        return value >= target - EPSILON

    if direction == "lower_is_better":

        return value <= target + EPSILON

    raise ValueError(
        "Invalid numerical validation direction"
    )


def classify_target_outcome(
    baseline_value,
    optimized_value,
    target,
    direction,
):

    if direction not in (
        "higher_is_better",
        "lower_is_better",
    ):

        raise ValueError(
            "Invalid numerical validation direction"
        )

    before_satisfied = target_satisfied(
        baseline_value,
        target,
        direction,
    )

    after_satisfied = target_satisfied(
        optimized_value,
        target,
        direction,
    )

    if before_satisfied and after_satisfied:

        return "already_satisfied"

    if after_satisfied:

        return "target_achieved"

    if before_satisfied:

        return "regressed"

    if values_equal(
        baseline_value,
        optimized_value,
    ):

        return "no_improvement"

    if direction == "higher_is_better":

        improved = (
            optimized_value > baseline_value
        )

    else:

        improved = (
            optimized_value < baseline_value
        )

    if improved:

        return "partially_achieved"

    return "regressed"


def extract_validation_targets(
    baseline_plan: dict,
) -> list[dict]:

    if not isinstance(baseline_plan, dict):

        raise ValueError(
            "Baseline improvement plan must be a dictionary"
        )

    targets = {}

    for section in RUN_PLAN_SECTIONS:

        groups = baseline_plan.get(
            section,
            [],
        )

        if not isinstance(groups, list):

            raise ValueError(
                f"Invalid improvement section: {section}"
            )

        for group in groups:

            if not isinstance(group, dict):

                raise ValueError(
                    "Invalid improvement group"
                )

            group_code = group.get(
                "group_code"
            )

            if (
                not isinstance(group_code, str)
                or not group_code.strip()
            ):

                raise ValueError(
                    "Improvement group code is required"
                )

            checks = group.get(
                "validation_checks",
                [],
            )

            if not isinstance(checks, list):

                raise ValueError(
                    "Validation checks must be a list"
                )

            for check in checks:

                if not isinstance(check, dict):

                    raise ValueError(
                        "Invalid validation check"
                    )

                trace_id = check.get(
                    "trace_id"
                )

                metric = check.get(
                    "metric"
                )

                target = check.get(
                    "target"
                )

                if not is_valid_trace_id(
                    trace_id
                ):

                    raise ValueError(
                        "Validation check requires a valid trace ID"
                    )

                if (
                    not isinstance(metric, str)
                    or not metric.strip()
                ):

                    raise ValueError(
                        "Validation metric is required"
                    )

                direction = (
                    get_validation_direction(metric)
                )

                if target is not None:

                    if not is_valid_validation_value(
                        metric,
                        target,
                    ):

                        raise ValueError(
                            f"Invalid validation target: {metric}"
                        )

                elif direction in (
                    "higher_is_better",
                    "lower_is_better",
                ):

                    raise ValueError(
                        f"Numerical target is missing: {metric}"
                    )

                key = (
                    trace_id,
                    metric,
                    target,
                )

                if key not in targets:

                    targets[key] = {
                        "baseline_trace_id": trace_id,
                        "metric": metric,
                        "target": target,
                        "direction": direction,
                        "group_codes": [],
                        "sections": [],
                        "procedures": [],
                        "baseline_current_values": [],
                        "source_check_count": 0,
                        "requires_manual_verification": False,
                    }

                item = targets[key]

                item["source_check_count"] += 1

                if group_code not in item["group_codes"]:

                    item["group_codes"].append(
                        group_code
                    )

                if section not in item["sections"]:

                    item["sections"].append(
                        section
                    )

                procedure = check.get(
                    "procedure"
                )

                if (
                    isinstance(procedure, str)
                    and procedure.strip()
                    and procedure not in item["procedures"]
                ):

                    item["procedures"].append(
                        procedure
                    )

                item[
                    "baseline_current_values"
                ].append(
                    deepcopy(
                        check.get("current_value")
                    )
                )

                if group.get(
                    "requires_manual_verification"
                ) is True:

                    item[
                        "requires_manual_verification"
                    ] = True

    return sorted(
        targets.values(),
        key=lambda item: (
            item["baseline_trace_id"],
            item["metric"],
            (
                item["target"]
                if item["target"] is not None
                else -1
            ),
        ),
    )


def build_pair_index(
    comparisons: list[dict],
) -> dict:

    if not isinstance(comparisons, list):

        raise ValueError(
            "Comparisons must be a list"
        )

    index = {}

    optimized_ids = set()

    for comparison in comparisons:

        if not isinstance(comparison, dict):

            raise ValueError(
                "Invalid comparison object"
            )

        baseline_id = comparison.get(
            "baseline_trace_id"
        )

        optimized_id = comparison.get(
            "optimized_trace_id"
        )

        if not (
            is_valid_trace_id(baseline_id)
            and is_valid_trace_id(optimized_id)
        ):

            raise ValueError(
                "Comparison requires valid trace IDs"
            )

        if baseline_id in index:

            raise ValueError(
                f"Duplicate baseline trace ID: {baseline_id}"
            )

        if optimized_id in optimized_ids:

            raise ValueError(
                f"Duplicate optimized trace ID: {optimized_id}"
            )

        index[baseline_id] = comparison

        optimized_ids.add(
            optimized_id
        )

    return index


def build_result_index(
    results: list[dict],
) -> dict:

    if not isinstance(results, list):

        raise ValueError(
            "Evaluation results must be a list"
        )

    index = {}

    for result in results:

        if not isinstance(result, dict):

            raise ValueError(
                "Invalid evaluation result"
            )

        trace_id = result.get(
            "trace_id"
        )

        if not is_valid_trace_id(trace_id):

            raise ValueError(
                "Evaluation result requires a valid trace ID"
            )

        if trace_id in index:

            raise ValueError(
                f"Duplicate evaluation trace ID: {trace_id}"
            )

        index[trace_id] = result

    return index


def extract_metric_values(
    metric,
    comparison,
):

    metrics = comparison.get(
        "metric_comparisons"
    )

    if not isinstance(metrics, dict):

        return None, None, [
            "metric_comparisons_unavailable"
        ]

    item = metrics.get(metric)

    if not isinstance(item, dict):

        return None, None, [
            "metric_comparison_unavailable"
        ]

    if item.get("comparable") is not True:

        reasons = item.get(
            "exclusion_reasons"
        ) or []

        return None, None, [
            "metric_not_comparable",
            *reasons,
        ]

    before = item.get(
        "baseline_value"
    )

    after = item.get(
        "optimized_value"
    )

    if not (
        is_valid_validation_value(metric, before)
        and is_valid_validation_value(metric, after)
    ):

        return None, None, [
            "invalid_comparison_values"
        ]

    return before, after, []


def extract_contradicted_claim_count(
    result,
    expected_score,
):

    if not isinstance(result, dict):

        return None

    reliability = result.get(
        "faithfulness_reliability"
    )

    details = result.get(
        "faithfulness_details"
    )

    diagnosis = result.get(
        "diagnosis"
    )

    metrics = result.get(
        "metrics"
    )

    if not all(
        isinstance(item, dict)
        for item in (
            reliability,
            details,
            diagnosis,
            metrics,
        )
    ):

        return None

    if (
        reliability.get("status") != "provisional"
        or reliability.get("usable_for_diagnosis") is not True
        or reliability.get("requires_review") is not False
        or diagnosis.get("faithfulness_used_for_diagnosis") is not True
        or diagnosis.get("requires_evaluator_review") is not False
    ):

        return None

    audit = details.get(
        "numerical_audit"
    )

    if (
        not isinstance(audit, dict)
        or audit.get("requires_review") is not False
        or audit.get("status") not in (
            "no_discrepancy_detected",
            "not_applicable",
        )
    ):

        return None

    claims = details.get(
        "claims"
    )

    total = details.get(
        "total_claims"
    )

    if (
        not isinstance(claims, list)
        or not is_valid_count(total)
        or total == 0
        or len(claims) != total
    ):

        return None

    counts = Counter()

    allowed_verdicts = {
        "supported",
        "contradicted",
        "not_enough_information",
    }

    for claim in claims:

        if not isinstance(claim, dict):

            return None

        text = claim.get("claim")

        verdict = claim.get("verdict")

        if (
            not isinstance(text, str)
            or not text.strip()
            or verdict not in allowed_verdicts
        ):

            return None

        counts[verdict] += 1

    expected_counts = {
        "supported_claims":
            counts["supported"],

        "contradicted_claims":
            counts["contradicted"],

        "unverifiable_claims":
            counts["not_enough_information"],
    }

    for field, count in expected_counts.items():

        observed = details.get(field)

        if (
            not is_valid_count(observed)
            or observed != count
        ):

            return None

    calculated_score = round(
        counts["supported"] / total,
        4,
    )

    score_values = [
        expected_score,
        metrics.get("faithfulness_score"),
        reliability.get("raw_score"),
        reliability.get("diagnostic_score"),
        details.get("faithfulness_score"),
    ]

    if not all(
        values_equal(value, calculated_score)
        for value in score_values
    ):

        return None

    findings = diagnosis.get(
        "findings"
    )

    if not isinstance(findings, list):

        return None

    if not all(
        isinstance(finding, dict)
        and isinstance(
            finding.get("code"),
            str,
        )
        for finding in findings
    ):

        return None

    finding_count = sum(
        finding.get("code") == "contradicted_claim"
        for finding in findings
    )

    if finding_count != counts["contradicted"]:

        return None

    return counts["contradicted"]


def extract_claim_count_values(
    comparison,
    resolution,
    baseline_result,
    optimized_result,
):

    before_score, after_score, reasons = (
        extract_metric_values(
            "faithfulness_score",
            comparison,
        )
    )

    if reasons:

        return None, None, reasons

    if not isinstance(resolution, dict):

        return None, None, [
            "failure_resolution_unavailable"
        ]

    if (
        resolution.get("baseline_trace_id")
        != comparison["baseline_trace_id"]
        or resolution.get("optimized_trace_id")
        != comparison["optimized_trace_id"]
    ):

        return None, None, [
            "failure_resolution_identity_mismatch"
        ]

    transitions = resolution.get(
        "transitions"
    )

    if not isinstance(transitions, dict):

        return None, None, [
            "claim_transition_unavailable"
        ]

    transition = transitions.get(
        "contradicted_claim"
    )

    if not isinstance(transition, dict):

        return None, None, [
            "claim_transition_unavailable"
        ]

    if transition.get("status") not in (
        "resolved",
        "persistent",
        "newly_introduced",
        "no_detected_failure",
    ):

        return None, None, [
            "claim_transition_indeterminate"
        ]

    before = extract_contradicted_claim_count(
        baseline_result,
        before_score,
    )

    after = extract_contradicted_claim_count(
        optimized_result,
        after_score,
    )

    if before is None or after is None:

        return None, None, [
            "claim_evidence_unavailable_or_inconsistent"
        ]

    expected_transition = {
        (True, True): "persistent",
        (True, False): "resolved",
        (False, True): "newly_introduced",
        (False, False): "no_detected_failure",
    }[
        (before > 0, after > 0)
    ]

    if (
        transition["status"]
        != expected_transition
    ):

        return None, None, [
            "claim_transition_inconsistent"
        ]

    return before, after, []


def build_validation_result(target):

    return {
        **deepcopy(target),
        "optimized_trace_id": None,
        "baseline_value": None,
        "optimized_value": None,
        "absolute_change": None,
        "baseline_target_satisfied": None,
        "optimized_target_satisfied": None,
        "status": "indeterminate",
        "automatically_validated": False,
        "action_implementation_verified": False,
        "exclusion_reasons": [],
    }


def validate_recommendation_target(
    target,
    comparison=None,
    resolution=None,
    baseline_result=None,
    optimized_result=None,
):

    result = build_validation_result(
        target
    )

    metric = target["metric"]

    direction = target["direction"]

    target_value = target["target"]

    if comparison is not None:

        if (
            comparison.get("baseline_trace_id")
            != target["baseline_trace_id"]
        ):

            result["exclusion_reasons"] = [
                "baseline_trace_identity_mismatch"
            ]

            return result

        result["optimized_trace_id"] = (
            comparison.get("optimized_trace_id")
        )

    if (
        direction == "manual"
        or target_value is None
    ):

        result["status"] = (
            "manual_review_required"
        )

        result["requires_manual_verification"] = True

        result["exclusion_reasons"] = [
            "no_automated_numerical_target"
        ]

        return result

    if comparison is None:

        result["exclusion_reasons"] = [
            "baseline_trace_not_matched"
        ]

        return result

    if target.get(
        "requires_manual_verification"
    ) is True:

        result["status"] = (
            "manual_review_required"
        )

        result["exclusion_reasons"] = [
            "advisor_requires_manual_verification"
        ]

        return result

    if metric == "evaluation_error_count":

        result["status"] = (
            "manual_review_required"
        )

        result["requires_manual_verification"] = True

        result["exclusion_reasons"] = [
            "evaluation_execution_coverage_requires_verification"
        ]

        return result

    if metric == "contradicted_claims":

        before, after, reasons = (
            extract_claim_count_values(
                comparison,
                resolution,
                baseline_result,
                optimized_result,
            )
        )

    else:

        before, after, reasons = (
            extract_metric_values(
                metric,
                comparison,
            )
        )

    if reasons:

        result["exclusion_reasons"] = list(
            dict.fromkeys(reasons)
        )

        return result

    result["baseline_value"] = before

    result["optimized_value"] = after

    original_values = target.get(
        "baseline_current_values",
        [],
    )

    if not original_values:

        result["exclusion_reasons"] = [
            "original_baseline_value_unavailable"
        ]

        return result

    for original in original_values:

        if not is_valid_validation_value(
            metric,
            original,
        ):

            result["exclusion_reasons"] = [
                "original_baseline_value_invalid_or_missing"
            ]

            return result

        if not values_equal(
            original,
            before,
        ):

            result["exclusion_reasons"] = [
                "original_baseline_value_mismatch"
            ]

            return result

    result["absolute_change"] = round(
        after - before,
        4,
    )

    result["baseline_target_satisfied"] = (
        target_satisfied(
            before,
            target_value,
            direction,
        )
    )

    result["optimized_target_satisfied"] = (
        target_satisfied(
            after,
            target_value,
            direction,
        )
    )

    result["status"] = (
        classify_target_outcome(
            before,
            after,
            target_value,
            direction,
        )
    )

    result["automatically_validated"] = True

    return result


def safe_rate(numerator, denominator):

    if denominator == 0:

        return None

    return round(
        numerator / denominator,
        4,
    )


def summarize_recommendation_validation(
    validations: list[dict],
) -> dict:

    counts = {
        status: 0
        for status in VALIDATION_STATUSES
    }

    exclusion_counts = Counter()

    affected_ids = set()

    validated_ids = set()

    automatic_count = 0

    eligible_automatic_count = 0

    actionable_count = 0

    achieved_count = 0

    for item in validations:

        status = item["status"]

        if status not in counts:

            raise ValueError(
                f"Unknown validation status: {status}"
            )

        counts[status] += 1

        affected_ids.add(
            item["baseline_trace_id"]
        )

        exclusion_counts.update(
            set(
                item.get(
                    "exclusion_reasons",
                    [],
                )
            )
        )

        if status != "manual_review_required":

            eligible_automatic_count += 1

        if item.get(
            "automatically_validated"
        ) is True:

            automatic_count += 1

            validated_ids.add(
                item["baseline_trace_id"]
            )

            if item.get(
                "baseline_target_satisfied"
            ) is False:

                actionable_count += 1

                if status == "target_achieved":

                    achieved_count += 1

    return {
        "total_target_count": len(validations),

        "automatic_candidate_count":
            eligible_automatic_count,

        "automatically_validated_count":
            automatic_count,

        "manual_review_count":
            counts["manual_review_required"],

        "indeterminate_count":
            counts["indeterminate"],

        "target_achieved_count":
            counts["target_achieved"],

        "partially_achieved_count":
            counts["partially_achieved"],

        "no_improvement_count":
            counts["no_improvement"],

        "regressed_count":
            counts["regressed"],

        "already_satisfied_count":
            counts["already_satisfied"],

        "actionable_validated_target_count":
            actionable_count,

        "target_achievement_rate":
            safe_rate(
                achieved_count,
                actionable_count,
            ),

        "automatic_validation_coverage":
            safe_rate(
                automatic_count,
                eligible_automatic_count,
            ),

        "overall_validation_coverage":
            safe_rate(
                automatic_count,
                len(validations),
            ),

        "affected_baseline_trace_count":
            len(affected_ids),

        "validated_baseline_trace_count":
            len(validated_ids),

        "status_counts": counts,

        "exclusion_reason_counts": dict(
            sorted(
                exclusion_counts.items()
            )
        ),
    }


def validate_run_recommendations(
    baseline_plan: dict,
    pair_comparisons: list[dict],
    failure_resolutions: list[dict] | None = None,
    baseline_results: list[dict] | None = None,
    optimized_results: list[dict] | None = None,
) -> dict:

    targets = extract_validation_targets(
        baseline_plan
    )

    comparison_index = build_pair_index(
        pair_comparisons
    )

    resolution_index = build_pair_index(
        failure_resolutions
        if failure_resolutions is not None
        else []
    )

    baseline_index = build_result_index(
        baseline_results
        if baseline_results is not None
        else []
    )

    optimized_index = build_result_index(
        optimized_results
        if optimized_results is not None
        else []
    )

    validations = []

    for target in targets:

        baseline_id = target[
            "baseline_trace_id"
        ]

        comparison = comparison_index.get(
            baseline_id
        )

        resolution = resolution_index.get(
            baseline_id
        )

        baseline_result = baseline_index.get(
            baseline_id
        )

        optimized_result = None

        if comparison is not None:

            optimized_result = (
                optimized_index.get(
                    comparison["optimized_trace_id"]
                )
            )

        validation = validate_recommendation_target(
            target=target,
            comparison=comparison,
            resolution=resolution,
            baseline_result=baseline_result,
            optimized_result=optimized_result,
        )

        validations.append(
            validation
        )

    summary = (
        summarize_recommendation_validation(
            validations
        )
    )

    source_check_count = sum(
        target["source_check_count"]
        for target in targets
    )

    group_validations = {}

    for validation in validations:

        for group_code in validation["group_codes"]:

            group_validations.setdefault(
                group_code,
                [],
            ).append(validation)

    groups = [
        {
            "group_code": group_code,
            **summarize_recommendation_validation(
                items
            ),
        }

        for group_code, items in sorted(
            group_validations.items()
        )
    ]

    return {
        "method": (
            "paired_recommendation_target_validation"
        ),

        "source_validation_check_count":
            source_check_count,

        "unique_validation_target_count":
            len(targets),

        "duplicate_validation_check_count":
            source_check_count - len(targets),

        "matched_pair_count":
            len(pair_comparisons),

        "summary": summary,

        "group_summaries": groups,

        "validations": validations,

        "limitations": [
            (
                "Targets are evaluated against the original "
                "baseline improvement plan."
            ),
            (
                "Duplicate targets for the same baseline trace, "
                "metric and target value are counted once."
            ),
            (
                "Achievement rates exclude manual reviews, "
                "indeterminate targets and already satisfied targets."
            ),
            (
                "Validation coverage must be considered alongside "
                "target achievement rates."
            ),
            (
                "Target achievement does not prove that a "
                "recommended action was implemented."
            ),
            (
                "Faithfulness and claim-count validation "
                "remain dependent on provisional AI judge evidence."
            ),
            (
                "Fewer contradicted claims do not establish "
                "answer completeness or factual correctness."
            ),
            (
                "Evaluation execution error targets require "
                "separate evaluation coverage verification."
            ),
            (
                "Group summaries may overlap and must not "
                "be added together to calculate global totals."
            ),
            (
                "Recommendation validation does not establish "
                "deployment readiness."
            ),
        ],
    }
