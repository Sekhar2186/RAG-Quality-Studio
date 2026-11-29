
from collections import Counter
from dataclasses import dataclass
from math import isfinite
from statistics import mean

from app.services.comparison_eligibility_service import (
    METRIC_NAMES,
)

from app.services.metric_comparison_service import (
    valid_metric_value,
    LATENCY_METRIC,
)

from app.services.failure_resolution_service import (
    FAILURE_SIGNALS,
    RESOLUTION_STATUSES,
)

from app.services.recommendation_validation_service import (
    VALIDATION_STATUSES,
    build_pair_index,
)


VERDICT_STATUSES = (
    "improved",
    "improved_with_regressions",
    "mixed_results",
    "regressed",
    "no_meaningful_change",
    "insufficient_evidence",
)


QUALITY_METRICS = tuple(
    metric
    for metric in METRIC_NAMES
    if metric != LATENCY_METRIC
)


DEFAULT_REQUIRED_METRICS = (
    "recall_at_k",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
)


CRITICAL_FAILURE_SIGNALS = (
    "citation_failure",
    "contradicted_claim",
)


EPSILON = 1e-9


def valid_number(value):

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    try:
        return isfinite(value)

    except OverflowError:
        return False


def valid_count(value):

    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 0
    )


def safe_rate(numerator, denominator):

    if denominator == 0:
        return None

    return round(
        numerator / denominator,
        4,
    )


@dataclass(frozen=True)
class VerdictPolicy:

    minimum_matched_pairs: int = 5

    minimum_matching_coverage: float = 0.8

    minimum_metric_coverage: float = 0.8

    minimum_failure_coverage: float = 0.8

    minimum_validation_coverage: float = 0.8

    minimum_quality_change: float = 0.01

    minimum_latency_change: float = 0.1

    required_metrics: tuple = DEFAULT_REQUIRED_METRICS

    require_latency: bool = False

    require_complete_matching: bool = False

    block_changed_benchmark: bool = True

    def __post_init__(self):

        if (
            not valid_count(
                self.minimum_matched_pairs
            )
            or self.minimum_matched_pairs == 0
        ):

            raise ValueError(
                "Minimum matched pairs must be positive"
            )

        coverage_fields = (
            "minimum_matching_coverage",
            "minimum_metric_coverage",
            "minimum_failure_coverage",
            "minimum_validation_coverage",
        )

        for field in coverage_fields:

            value = getattr(self, field)

            if (
                not valid_number(value)
                or not 0 < value <= 1
            ):

                raise ValueError(
                    f"Invalid policy coverage: {field}"
                )

        if (
            not valid_number(
                self.minimum_quality_change
            )
            or not 0 < self.minimum_quality_change <= 1
        ):

            raise ValueError(
                "Invalid meaningful quality change"
            )

        if (
            not valid_number(
                self.minimum_latency_change
            )
            or self.minimum_latency_change <= 0
        ):

            raise ValueError(
                "Invalid meaningful latency change"
            )

        if (
            not isinstance(
                self.required_metrics,
                tuple,
            )
            or not self.required_metrics
            or not all(
                isinstance(metric, str)
                and metric in QUALITY_METRICS
                for metric in self.required_metrics
            )
            or len(set(self.required_metrics))
            != len(self.required_metrics)
        ):

            raise ValueError(
                "Invalid required quality metrics"
            )

        for field in (
            "require_latency",
            "require_complete_matching",
            "block_changed_benchmark",
        ):

            if not isinstance(
                getattr(self, field),
                bool,
            ):

                raise ValueError(
                    f"Invalid boolean policy: {field}"
                )

    def to_dict(self):

        return {
            "minimum_matched_pairs":
                self.minimum_matched_pairs,

            "minimum_matching_coverage":
                self.minimum_matching_coverage,

            "minimum_metric_coverage":
                self.minimum_metric_coverage,

            "minimum_failure_coverage":
                self.minimum_failure_coverage,

            "minimum_validation_coverage":
                self.minimum_validation_coverage,

            "minimum_quality_change":
                self.minimum_quality_change,

            "minimum_latency_change":
                self.minimum_latency_change,

            "required_metrics":
                list(self.required_metrics),

            "require_latency":
                self.require_latency,

            "require_complete_matching":
                self.require_complete_matching,

            "block_changed_benchmark":
                self.block_changed_benchmark,
        }


def classify_meaningful_change(
    metric,
    baseline_value,
    optimized_value,
    policy,
):

    if metric not in METRIC_NAMES:

        raise ValueError(
            f"Unknown metric: {metric}"
        )

    if not (
        valid_metric_value(
            metric,
            baseline_value,
        )
        and valid_metric_value(
            metric,
            optimized_value,
        )
    ):

        return "not_comparable"

    difference = (
        optimized_value - baseline_value
    )

    if metric == LATENCY_METRIC:

        threshold = (
            policy.minimum_latency_change
        )

        difference = -difference

    else:

        threshold = (
            policy.minimum_quality_change
        )

    if abs(difference) + EPSILON < threshold:

        return "unchanged"

    if difference > 0:

        return "improved"

    if difference < 0:

        return "regressed"

    return "unchanged"


def validate_matching_report(matching):

    if not isinstance(matching, dict):

        raise ValueError(
            "Matching report must be a dictionary"
        )

    count_fields = (
        "baseline_trace_count",
        "optimized_trace_count",
        "matched_count",
    )

    for field in count_fields:

        if not valid_count(
            matching.get(field)
        ):

            raise ValueError(
                f"Invalid matching count: {field}"
            )

    baseline_count = matching[
        "baseline_trace_count"
    ]

    optimized_count = matching[
        "optimized_trace_count"
    ]

    matched_count = matching[
        "matched_count"
    ]

    if matched_count > min(
        baseline_count,
        optimized_count,
    ):

        raise ValueError(
            "Matched count exceeds trace count"
        )

    pairs = matching.get("matched_pairs")

    index = build_pair_index(pairs)

    if len(index) != matched_count:

        raise ValueError(
            "Matching count does not match pair list"
        )

    return index


def validate_pair_alignment(
    matching_index,
    records,
    name,
):

    index = build_pair_index(records)

    if set(index) != set(matching_index):

        raise ValueError(
            f"{name} does not contain the same matched pairs"
        )

    for baseline_id, item in index.items():

        expected = matching_index[baseline_id]

        if (
            item["optimized_trace_id"]
            != expected["optimized_trace_id"]
        ):

            raise ValueError(
                f"{name} contains mismatched trace identities"
            )

    return index


def assess_matching_evidence(
    matching,
    policy,
):

    baseline_count = matching[
        "baseline_trace_count"
    ]

    optimized_count = matching[
        "optimized_trace_count"
    ]

    matched_count = matching[
        "matched_count"
    ]

    baseline_coverage = safe_rate(
        matched_count,
        baseline_count,
    )

    optimized_coverage = safe_rate(
        matched_count,
        optimized_count,
    )

    reasons = []

    if matched_count < policy.minimum_matched_pairs:

        reasons.append(
            "insufficient_matched_questions"
        )

    if (
        baseline_count == 0
        or matched_count / baseline_count
        < policy.minimum_matching_coverage
    ):

        reasons.append(
            "insufficient_baseline_matching_coverage"
        )

    if (
        optimized_count == 0
        or matched_count / optimized_count
        < policy.minimum_matching_coverage
    ):

        reasons.append(
            "insufficient_optimized_matching_coverage"
        )

    complete_matching = (
        matched_count > 0
        and matched_count == baseline_count
        and matched_count == optimized_count
    )

    if (
        policy.require_complete_matching
        and not complete_matching
    ):

        reasons.append(
            "complete_matching_required"
        )

    return {
        "baseline_trace_count":
            baseline_count,

        "optimized_trace_count":
            optimized_count,

        "matched_pair_count":
            matched_count,

        "baseline_matching_coverage":
            baseline_coverage,

        "optimized_matching_coverage":
            optimized_coverage,

        "complete_matching":
            complete_matching,

        "sufficient":
            not reasons,

        "blocking_reasons":
            reasons,
    }


def assess_benchmark_evidence(
    eligibility_assessments,
    policy,
):

    changed_references = []

    changed_relevance = []

    changed_contexts = []

    for assessment in eligibility_assessments:

        trace_id = assessment[
            "baseline_trace_id"
        ]

        reference = assessment.get(
            "reference_compatibility"
        )

        relevance = assessment.get(
            "relevance_compatibility"
        )

        contexts = assessment.get(
            "context_consistency"
        )

        if not all(
            isinstance(item, dict)
            for item in (
                reference,
                relevance,
                contexts,
            )
        ):

            raise ValueError(
                "Incomplete benchmark eligibility assessment"
            )

        if reference.get("status") == "changed_reference":

            changed_references.append(
                trace_id
            )

        if (
            relevance.get("status")
            == "changed_relevance_labels"
        ):

            changed_relevance.append(
                trace_id
            )

        if (
            contexts.get("status")
            == "changed_context_content"
        ):

            changed_contexts.append(
                trace_id
            )

    warnings = []

    if changed_references:

        warnings.append(
            "reference_answers_changed"
        )

    if changed_relevance:

        warnings.append(
            "relevance_labels_changed"
        )

    if changed_contexts:

        warnings.append(
            "shared_context_content_changed"
        )

    reasons = (
        list(warnings)
        if policy.block_changed_benchmark
        else []
    )

    return {
        "changed_reference_trace_ids":
            sorted(changed_references),

        "changed_relevance_trace_ids":
            sorted(changed_relevance),

        "changed_context_trace_ids":
            sorted(changed_contexts),

        "warnings":
            warnings,

        "blocking_reasons":
            reasons,

        "sufficient":
            not reasons,
    }


def assess_metric_evidence(
    pair_comparisons,
    policy,
):

    total = len(pair_comparisons)

    required_metrics = set(
        policy.required_metrics
    )

    if policy.require_latency:

        required_metrics.add(
            LATENCY_METRIC
        )

    summaries = {}

    reasons = []

    improved_trace_ids = set()

    regressed_trace_ids = set()

    latency_improved_trace_ids = set()

    latency_regressed_trace_ids = set()

    for metric in METRIC_NAMES:

        before_values = []

        after_values = []

        improved_ids = []

        regressed_ids = []

        unchanged_ids = []

        excluded_ids = []

        exclusion_reasons = Counter()

        for pair in pair_comparisons:

            trace_id = pair[
                "baseline_trace_id"
            ]

            comparisons = pair.get(
                "metric_comparisons"
            )

            if not isinstance(
                comparisons,
                dict,
            ):

                raise ValueError(
                    "Metric comparison map is missing"
                )

            item = comparisons.get(metric)

            if not isinstance(item, dict):

                excluded_ids.append(trace_id)

                exclusion_reasons[
                    "metric_comparison_missing"
                ] += 1

                continue

            if item.get("comparable") is not True:

                excluded_ids.append(trace_id)

                raw_reasons = item.get(
                    "exclusion_reasons"
                )

                if (
                    isinstance(raw_reasons, list)
                    and all(
                        isinstance(reason, str)
                        for reason in raw_reasons
                    )
                ):

                    exclusion_reasons.update(
                        set(raw_reasons)
                        or {"metric_not_comparable"}
                    )

                else:

                    exclusion_reasons[
                        "metric_not_comparable"
                    ] += 1

                continue

            before = item.get(
                "baseline_value"
            )

            after = item.get(
                "optimized_value"
            )

            direction = (
                classify_meaningful_change(
                    metric,
                    before,
                    after,
                    policy,
                )
            )

            if direction == "not_comparable":

                excluded_ids.append(trace_id)

                exclusion_reasons[
                    "invalid_comparison_values"
                ] += 1

                continue

            before_values.append(before)

            after_values.append(after)

            if direction == "improved":

                improved_ids.append(trace_id)

            elif direction == "regressed":

                regressed_ids.append(trace_id)

            else:

                unchanged_ids.append(trace_id)

        comparable_count = len(
            before_values
        )

        coverage = safe_rate(
            comparable_count,
            total,
        )

        coverage_sufficient = (
            total > 0
            and comparable_count / total
            >= policy.minimum_metric_coverage
        )

        if (
            metric in required_metrics
            and not coverage_sufficient
        ):

            reasons.append(
                f"insufficient_metric_coverage:{metric}"
            )

        baseline_mean = None

        optimized_mean = None

        absolute_change = None

        aggregate_direction = "not_comparable"

        if comparable_count:

            baseline_mean = mean(
                before_values
            )

            optimized_mean = mean(
                after_values
            )

            absolute_change = (
                optimized_mean - baseline_mean
            )

            aggregate_direction = (
                classify_meaningful_change(
                    metric,
                    baseline_mean,
                    optimized_mean,
                    policy,
                )
            )

        summaries[metric] = {
            "required":
                metric in required_metrics,

            "comparable_pair_count":
                comparable_count,

            "excluded_pair_count":
                len(excluded_ids),

            "comparison_coverage":
                coverage,

            "coverage_sufficient":
                coverage_sufficient,

            "baseline_mean":
                round(baseline_mean, 4)
                if baseline_mean is not None
                else None,

            "optimized_mean":
                round(optimized_mean, 4)
                if optimized_mean is not None
                else None,

            "absolute_change":
                round(absolute_change, 4)
                if absolute_change is not None
                else None,

            "meaningful_direction":
                aggregate_direction,

            "improved_pair_count":
                len(improved_ids),

            "regressed_pair_count":
                len(regressed_ids),

            "unchanged_pair_count":
                len(unchanged_ids),

            "improved_trace_ids":
                sorted(improved_ids),

            "regressed_trace_ids":
                sorted(regressed_ids),

            "excluded_trace_ids":
                sorted(excluded_ids),

            "exclusion_reason_counts":
                dict(sorted(exclusion_reasons.items())),
        }

        if metric == LATENCY_METRIC:

            latency_improved_trace_ids.update(
                improved_ids
            )

            latency_regressed_trace_ids.update(
                regressed_ids
            )

        else:

            improved_trace_ids.update(
                improved_ids
            )

            regressed_trace_ids.update(
                regressed_ids
            )

    aggregate_improved = [
        metric
        for metric in QUALITY_METRICS
        if summaries[metric]["meaningful_direction"]
        == "improved"
        and summaries[metric]["coverage_sufficient"]
    ]

    aggregate_regressed = [
        metric
        for metric in QUALITY_METRICS
        if summaries[metric]["meaningful_direction"]
        == "regressed"
    ]

    return {
        "metrics":
            summaries,

        "aggregate_improved_quality_metrics":
            aggregate_improved,

        "aggregate_regressed_quality_metrics":
            aggregate_regressed,

        "improved_quality_trace_ids":
            sorted(improved_trace_ids),

        "regressed_quality_trace_ids":
            sorted(regressed_trace_ids),

        "latency_improved_trace_ids":
            sorted(latency_improved_trace_ids),

        "latency_regressed_trace_ids":
            sorted(latency_regressed_trace_ids),

        "sufficient":
            not reasons,

        "blocking_reasons":
            reasons,
    }


def expected_resolution_status(
    baseline_detected,
    optimized_detected,
):

    for value in (
        baseline_detected,
        optimized_detected,
    ):

        if (
            value is not None
            and not isinstance(value, bool)
        ):

            raise ValueError(
                "Invalid failure detection state"
            )

    if (
        baseline_detected is None
        or optimized_detected is None
    ):

        return "indeterminate"

    if baseline_detected:

        if optimized_detected:
            return "persistent"

        return "resolved"

    if optimized_detected:
        return "newly_introduced"

    return "no_detected_failure"


def assess_failure_evidence(
    failure_resolutions,
    policy,
):

    total = len(failure_resolutions)

    summaries = {}

    resolved_ids = set()

    persistent_ids = set()

    new_failure_ids = set()

    critical_new_failure_ids = set()

    indeterminate_ids = set()

    reasons = []

    for signal in FAILURE_SIGNALS:

        counts = Counter()

        signal_trace_ids = {
            status: []
            for status in RESOLUTION_STATUSES
        }

        for pair in failure_resolutions:

            trace_id = pair[
                "baseline_trace_id"
            ]

            transitions = pair.get(
                "transitions"
            )

            if not isinstance(
                transitions,
                dict,
            ):

                raise ValueError(
                    "Failure transition map is missing"
                )

            transition = transitions.get(
                signal
            )

            if not isinstance(
                transition,
                dict,
            ):

                status = "indeterminate"

            else:

                status = transition.get(
                    "status"
                )

                if status not in RESOLUTION_STATUSES:

                    raise ValueError(
                        "Invalid failure resolution status"
                    )

                expected = (
                    expected_resolution_status(
                        transition.get(
                            "baseline_detected"
                        ),
                        transition.get(
                            "optimized_detected"
                        ),
                    )
                )

                if status != expected:

                    raise ValueError(
                        "Inconsistent failure transition"
                    )

            counts[status] += 1

            signal_trace_ids[status].append(
                trace_id
            )

            if status == "resolved":

                resolved_ids.add(trace_id)

            elif status == "persistent":

                persistent_ids.add(trace_id)

            elif status == "newly_introduced":

                new_failure_ids.add(trace_id)

                if signal in CRITICAL_FAILURE_SIGNALS:

                    critical_new_failure_ids.add(
                        trace_id
                    )

            elif status == "indeterminate":

                indeterminate_ids.add(trace_id)

        comparable_count = (
            total - counts["indeterminate"]
        )

        coverage = safe_rate(
            comparable_count,
            total,
        )

        coverage_sufficient = (
            total > 0
            and comparable_count / total
            >= policy.minimum_failure_coverage
        )

        if not coverage_sufficient:

            reasons.append(
                f"insufficient_failure_coverage:{signal}"
            )

        summaries[signal] = {
            "comparison_coverage":
                coverage,

            "coverage_sufficient":
                coverage_sufficient,

            "comparable_pair_count":
                comparable_count,

            "status_counts": {
                status: counts[status]
                for status in RESOLUTION_STATUSES
            },

            "trace_ids": {
                status: sorted(ids)
                for status, ids
                in signal_trace_ids.items()
            },
        }

    return {
        "signals":
            summaries,

        "resolved_trace_ids":
            sorted(resolved_ids),

        "persistent_trace_ids":
            sorted(persistent_ids),

        "new_failure_trace_ids":
            sorted(new_failure_ids),

        "critical_new_failure_trace_ids":
            sorted(critical_new_failure_ids),

        "indeterminate_trace_ids":
            sorted(indeterminate_ids),

        "resolved_signal_count": sum(
            item["status_counts"]["resolved"]
            for item in summaries.values()
        ),

        "persistent_signal_count": sum(
            item["status_counts"]["persistent"]
            for item in summaries.values()
        ),

        "new_failure_signal_count": sum(
            item["status_counts"]["newly_introduced"]
            for item in summaries.values()
        ),

        "indeterminate_signal_count": sum(
            item["status_counts"]["indeterminate"]
            for item in summaries.values()
        ),

        "sufficient":
            not reasons,

        "blocking_reasons":
            reasons,
    }


def assess_recommendation_evidence(
    recommendation_validation,
    matching_index,
    policy,
):

    if not isinstance(
        recommendation_validation,
        dict,
    ):

        raise ValueError(
            "Recommendation validation report is required"
        )

    validations = recommendation_validation.get(
        "validations"
    )

    if not isinstance(validations, list):

        raise ValueError(
            "Recommendation validations must be a list"
        )

    counts = Counter()

    automatic_count = 0

    automatic_candidate_count = 0

    actionable_count = 0

    achieved_count = 0

    seen_targets = set()

    regressed_ids = set()

    manual_review_ids = set()

    indeterminate_ids = set()

    for item in validations:

        if not isinstance(item, dict):

            raise ValueError(
                "Invalid recommendation validation"
            )

        status = item.get("status")

        if status not in VALIDATION_STATUSES:

            raise ValueError(
                "Invalid recommendation validation status"
            )

        baseline_id = item.get(
            "baseline_trace_id"
        )

        if (
            not valid_count(baseline_id)
            or baseline_id == 0
        ):

            raise ValueError(
                "Invalid recommendation trace identity"
            )

        key = (
            baseline_id,
            item.get("metric"),
            item.get("target"),
        )

        if key in seen_targets:

            raise ValueError(
                "Duplicate recommendation validation target"
            )

        seen_targets.add(key)

        automatic = item.get(
            "automatically_validated"
        )

        if not isinstance(automatic, bool):

            raise ValueError(
                "Invalid automatic validation flag"
            )

        expected_automatic = status not in (
            "manual_review_required",
            "indeterminate",
        )

        if automatic != expected_automatic:

            raise ValueError(
                "Inconsistent recommendation validation"
            )

        counts[status] += 1

        if status != "manual_review_required":

            automatic_candidate_count += 1

        if automatic:

            expected_pair = matching_index.get(
                baseline_id
            )

            if (
                expected_pair is None
                or item.get("optimized_trace_id")
                != expected_pair["optimized_trace_id"]
            ):

                raise ValueError(
                    "Validated recommendation has no matching pair"
                )

            automatic_count += 1

            if (
                item.get("baseline_target_satisfied")
                is False
            ):

                actionable_count += 1

                if status == "target_achieved":

                    achieved_count += 1

        if status == "regressed":

            regressed_ids.add(
                baseline_id
            )

        elif status == "manual_review_required":

            manual_review_ids.add(
                baseline_id
            )

        elif status == "indeterminate":

            indeterminate_ids.add(
                baseline_id
            )

    coverage = safe_rate(
        automatic_count,
        automatic_candidate_count,
    )

    reasons = []

    if (
        automatic_candidate_count > 0
        and automatic_count
        / automatic_candidate_count
        < policy.minimum_validation_coverage
    ):

        reasons.append(
            "insufficient_recommendation_validation_coverage"
        )

    return {
        "total_target_count":
            len(validations),

        "automatically_validated_count":
            automatic_count,

        "automatic_candidate_count":
            automatic_candidate_count,

        "automatic_validation_coverage":
            coverage,

        "target_achievement_rate":
            safe_rate(
                achieved_count,
                actionable_count,
            ),

        "status_counts": {
            status: counts[status]
            for status in VALIDATION_STATUSES
        },

        "regressed_trace_ids":
            sorted(regressed_ids),

        "manual_review_trace_ids":
            sorted(manual_review_ids),

        "indeterminate_trace_ids":
            sorted(indeterminate_ids),

        "manual_review_required":
            bool(manual_review_ids),

        "sufficient":
            not reasons,

        "blocking_reasons":
            reasons,
    }


def determine_verdict(
    evidence_sufficient,
    positive_quality_evidence,
    negative_quality_evidence,
    aggregate_quality_improvement,
    latency_improvement=False,
    latency_regression=False,
):

    if not evidence_sufficient:

        return "insufficient_evidence"

    if (
        positive_quality_evidence
        and negative_quality_evidence
    ):

        if aggregate_quality_improvement:

            return "improved_with_regressions"

        return "mixed_results"

    if negative_quality_evidence:

        if latency_improvement:

            return "mixed_results"

        return "regressed"

    if positive_quality_evidence:

        if latency_regression:

            return "improved_with_regressions"

        return "improved"

    if (
        latency_improvement
        and latency_regression
    ):

        return "mixed_results"

    if latency_regression:

        return "regressed"

    if latency_improvement:

        return "improved"

    return "no_meaningful_change"


VERDICT_EXPLANATIONS = {
    "improved": (
        "Comparable evidence shows meaningful improvement "
        "without detected meaningful regressions."
    ),

    "improved_with_regressions": (
        "Meaningful improvements were observed, but "
        "some evaluated criteria or traces deteriorated."
    ),

    "mixed_results": (
        "Positive and negative evidence conflict. "
        "An unqualified improvement conclusion "
        "is not justified."
    ),

    "regressed": (
        "Meaningful deterioration was observed "
        "without sufficient positive evidence "
        "to establish an improvement."
    ),

    "no_meaningful_change": (
        "Comparable evidence does not show changes "
        "that exceed the configured decision thresholds."
    ),

    "insufficient_evidence": (
        "Evidence coverage or benchmark compatibility "
        "does not satisfy the configured verdict policy."
    ),
}


def generate_optimization_verdict(
    matching: dict,
    eligibility_assessments: list[dict],
    pair_comparisons: list[dict],
    failure_resolutions: list[dict],
    recommendation_validation: dict,
    policy: VerdictPolicy | None = None,
) -> dict:

    if policy is None:

        policy = VerdictPolicy()

    if not isinstance(
        policy,
        VerdictPolicy,
    ):

        raise ValueError(
            "Invalid optimization verdict policy"
        )

    matching_index = validate_matching_report(
        matching
    )

    validate_pair_alignment(
        matching_index,
        eligibility_assessments,
        "Eligibility assessments",
    )

    validate_pair_alignment(
        matching_index,
        pair_comparisons,
        "Metric comparisons",
    )

    validate_pair_alignment(
        matching_index,
        failure_resolutions,
        "Failure resolutions",
    )

    matching_evidence = assess_matching_evidence(
        matching,
        policy,
    )

    benchmark_evidence = assess_benchmark_evidence(
        eligibility_assessments,
        policy,
    )

    metric_evidence = assess_metric_evidence(
        pair_comparisons,
        policy,
    )

    failure_evidence = assess_failure_evidence(
        failure_resolutions,
        policy,
    )

    recommendation_evidence = (
        assess_recommendation_evidence(
            recommendation_validation,
            matching_index,
            policy,
        )
    )

    evidence_sections = {
        "matching":
            matching_evidence,

        "benchmark":
            benchmark_evidence,

        "metrics":
            metric_evidence,

        "failures":
            failure_evidence,

        "recommendations":
            recommendation_evidence,
    }

    blocking_reasons = []

    for section in evidence_sections.values():

        blocking_reasons.extend(
            section["blocking_reasons"]
        )

    blocking_reasons = list(
        dict.fromkeys(blocking_reasons)
    )

    evidence_sufficient = not blocking_reasons

    aggregate_improvement = bool(
        metric_evidence[
            "aggregate_improved_quality_metrics"
        ]
    )

    positive_quality_evidence = bool(
        aggregate_improvement
        or metric_evidence[
            "improved_quality_trace_ids"
        ]
        or failure_evidence[
            "resolved_trace_ids"
        ]
    )

    negative_quality_evidence = bool(
        metric_evidence[
            "aggregate_regressed_quality_metrics"
        ]
        or metric_evidence[
            "regressed_quality_trace_ids"
        ]
        or failure_evidence[
            "new_failure_trace_ids"
        ]
        or recommendation_evidence[
            "regressed_trace_ids"
        ]
    )

    latency = metric_evidence[
        "metrics"
    ][LATENCY_METRIC]

    latency_improvement = (
        latency["coverage_sufficient"]
        and latency["meaningful_direction"]
        == "improved"
    )

    latency_regression = bool(
        latency["regressed_trace_ids"]
        or latency["meaningful_direction"]
        == "regressed"
    )

    verdict = determine_verdict(
        evidence_sufficient=
            evidence_sufficient,

        positive_quality_evidence=
            positive_quality_evidence,

        negative_quality_evidence=
            negative_quality_evidence,

        aggregate_quality_improvement=
            aggregate_improvement,

        latency_improvement=
            latency_improvement,

        latency_regression=
            latency_regression,
    )

    warnings = list(
        benchmark_evidence["warnings"]
    )

    if not matching_evidence[
        "complete_matching"
    ]:

        warnings.append(
            "benchmark_matching_is_incomplete"
        )

    if failure_evidence[
        "persistent_trace_ids"
    ]:

        warnings.append(
            "persistent_failures_remain"
        )

    if failure_evidence[
        "critical_new_failure_trace_ids"
    ]:

        warnings.append(
            "critical_new_failure_signals_detected"
        )

    if failure_evidence[
        "indeterminate_trace_ids"
    ]:

        warnings.append(
            "some_failure_transitions_are_indeterminate"
        )

    if recommendation_evidence[
        "manual_review_required"
    ]:

        warnings.append(
            "manual_recommendation_review_pending"
        )

    if recommendation_evidence[
        "indeterminate_trace_ids"
    ]:

        warnings.append(
            "some_recommendation_targets_are_indeterminate"
        )

    if not latency["coverage_sufficient"]:

        warnings.append(
            "latency_comparison_coverage_is_insufficient"
        )

    for metric, item in metric_evidence[
        "metrics"
    ].items():

        if not item["coverage_sufficient"]:

            warnings.append(
                f"incomplete_metric_evidence:{metric}"
            )

    warnings.append(
        "faithfulness_evidence_is_provisional"
    )

    next_actions = []

    if blocking_reasons:

        next_actions.append(
            "Resolve evidence coverage and benchmark "
            "compatibility issues before accepting "
            "the overall optimization verdict."
        )

    if failure_evidence[
        "critical_new_failure_trace_ids"
    ]:

        next_actions.append(
            "Prioritize newly introduced citation "
            "failures and contradicted claims."
        )

    if metric_evidence[
        "regressed_quality_trace_ids"
    ]:

        next_actions.append(
            "Inspect individual regressed traces, "
            "including those hidden by aggregate gains."
        )

    if latency_regression:

        next_actions.append(
            "Investigate latency regressions using "
            "controlled repeated timing measurements."
        )

    if failure_evidence[
        "persistent_trace_ids"
    ]:

        next_actions.append(
            "Investigate remaining failure signals "
            "and repeat the affected benchmark questions."
        )

    if recommendation_evidence[
        "manual_review_required"
    ]:

        next_actions.append(
            "Complete outstanding manual recommendation "
            "validation procedures."
        )

    if verdict == "improved":

        next_actions.append(
            "Confirm the observed improvement on an "
            "independent held-out benchmark."
        )

    if verdict == "no_meaningful_change":

        next_actions.append(
            "Review optimization effectiveness and "
            "test alternative improvement strategies."
        )

    next_actions.append(
        "Perform a separate deployment-readiness "
        "assessment before production use."
    )

    return {
        "method":
            "evidence_aware_optimization_verdict",

        "verdict":
            verdict,

        "explanation":
            VERDICT_EXPLANATIONS[verdict],

        "evidence_sufficient":
            evidence_sufficient,

        "policy":
            policy.to_dict(),

        "blocking_reasons":
            blocking_reasons,

        "warnings":
            list(dict.fromkeys(warnings)),

        "decision_signals": {
            "positive_quality_evidence":
                positive_quality_evidence,

            "negative_quality_evidence":
                negative_quality_evidence,

            "aggregate_quality_improvement":
                aggregate_improvement,

            "latency_improvement":
                latency_improvement,

            "latency_regression":
                latency_regression,

            "critical_new_failures_detected":
                bool(
                    failure_evidence[
                        "critical_new_failure_trace_ids"
                    ]
                ),
        },

        "evidence":
            evidence_sections,

        "next_actions":
            next_actions,

        "statistical_significance_established":
            False,

        "optimization_causation_established":
            False,

        "recommended_action_implementation_verified":
            False,

        "deployment_readiness_assessed":
            False,

        "limitations": [
            (
                "Verdicts depend on configurable "
                "engineering thresholds, not universal "
                "quality standards."
            ),
            (
                "Observed changes do not establish "
                "statistical significance."
            ),
            (
                "Improvement does not prove that a "
                "particular optimization caused the change."
            ),
            (
                "Faithfulness and claim-level evidence "
                "remain provisional AI judge assessments."
            ),
            (
                "Semantic similarity and exact match "
                "do not independently establish "
                "factual correctness."
            ),
            (
                "Failure signals overlap and must not "
                "be counted as independent root causes."
            ),
            (
                "Excluded evidence may conceal "
                "additional improvements or regressions."
            ),
            (
                "Recommendation target achievement "
                "does not verify implementation "
                "of the recommended actions."
            ),
            (
                "An optimization verdict is not "
                "a deployment-readiness verdict."
            ),
        ],
    }
