
from collections import Counter

from app.services.diagnosis_service import (
    RETRIEVAL_RECALL_THRESHOLD,
    SEMANTIC_SIMILARITY_THRESHOLD,
    FAITHFULNESS_THRESHOLD,
)

from app.services.metric_comparison_service import (
    valid_metric_value,
    get_diagnostic_faithfulness,
)


FAILURE_SIGNALS = (
    "retrieval_failure",
    "retrieval_ranking_issue",
    "missing_relevant_contexts",
    "citation_failure",
    "low_faithfulness",
    "unsupported_claim",
    "contradicted_claim",
    "low_semantic_similarity",
    "answer_quality_problem",
)


RESOLUTION_STATUSES = (
    "resolved",
    "persistent",
    "newly_introduced",
    "no_detected_failure",
    "indeterminate",
)


SIGNAL_COMPONENTS = {
    "retrieval_failure": "retrieval",
    "retrieval_ranking_issue": "retrieval",
    "missing_relevant_contexts": "retrieval",
    "citation_failure": "citation",
    "low_faithfulness": "generation",
    "unsupported_claim": "generation",
    "contradicted_claim": "generation",
    "low_semantic_similarity": "answer_quality",
    "answer_quality_problem": "answer_quality",
}


def get_diagnosis(result: dict) -> dict:

    diagnosis = result.get("diagnosis")

    return (
        diagnosis
        if isinstance(diagnosis, dict)
        else {}
    )


def get_findings(result: dict):

    findings = get_diagnosis(result).get(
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

    return findings


def get_finding_codes(result: dict):

    findings = get_findings(result)

    if findings is None:

        return None

    return {
        finding["code"]
        for finding in findings
    }


def get_metric_comparison(
    comparison: dict,
    metric: str,
) -> dict:

    comparisons = comparison.get(
        "metric_comparisons"
    ) or {}

    item = comparisons.get(metric)

    return (
        item
        if isinstance(item, dict)
        else {}
    )


def metric_is_comparable(
    comparison: dict,
    metric: str,
) -> bool:

    item = get_metric_comparison(
        comparison,
        metric,
    )

    return (
        item.get("comparable") is True
        and valid_metric_value(
            metric,
            item.get("baseline_value"),
        )
        and valid_metric_value(
            metric,
            item.get("optimized_value"),
        )
    )


def get_metric_exclusion_reasons(
    comparison: dict,
    metric: str,
) -> list[str]:

    item = get_metric_comparison(
        comparison,
        metric,
    )

    reasons = item.get(
        "exclusion_reasons"
    )

    if not isinstance(reasons, list):

        reasons = []

    return [
        f"{metric}:{reason}"
        for reason in reasons
    ] or [
        f"{metric}:comparison_unavailable"
    ]


def build_signal_state(
    detected,
    reasons=None,
    evidence=None,
) -> dict:

    return {
        "detected": detected,
        "evidence_available": (
            detected is not None
        ),
        "reasons": list(reasons or []),
        "evidence": dict(evidence or {}),
    }


def assess_threshold_signal(
    result: dict,
    comparison: dict,
    metric: str,
    threshold: float,
    side: str,
) -> dict:

    if not metric_is_comparable(
        comparison,
        metric,
    ):

        return build_signal_state(
            None,
            reasons=get_metric_exclusion_reasons(
                comparison,
                metric,
            ),
        )

    item = get_metric_comparison(
        comparison,
        metric,
    )

    value = item[f"{side}_value"]

    if metric == "faithfulness_score":

        actual_value, error = (
            get_diagnostic_faithfulness(
                result
            )
        )

        if error:

            return build_signal_state(
                None,
                reasons=[error],
            )

    else:

        actual_value = (
            result.get("metrics") or {}
        ).get(metric)

    if (
        not valid_metric_value(
            metric,
            actual_value,
        )
        or actual_value != value
    ):

        return build_signal_state(
            None,
            reasons=[
                f"{metric}:evaluation_value_mismatch"
            ],
        )

    return build_signal_state(
        value < threshold,
        evidence={
            "metric": metric,
            "value": value,
            "threshold": threshold,
        },
    )


def assess_finding_signal(
    result: dict,
    comparison: dict,
    finding_code: str,
    required_metric: str,
    side: str,
) -> dict:

    metric_state = assess_threshold_signal(
        result=result,
        comparison=comparison,
        metric=required_metric,
        threshold=0,
        side=side,
    )

    if not metric_state[
        "evidence_available"
    ]:

        return metric_state

    findings = get_findings(result)

    if findings is None:

        return build_signal_state(
            None,
            reasons=[
                "diagnosis_findings_unavailable"
            ],
        )

    matching_findings = [
        finding
        for finding in findings
        if finding["code"] == finding_code
    ]

    return build_signal_state(
        bool(matching_findings),
        evidence={
            "finding_code": finding_code,
            "finding_count": len(
                matching_findings
            ),
            "findings": [
                {
                    "code": finding["code"],
                    "severity": finding.get(
                        "severity"
                    ),
                    "evidence": finding.get(
                        "evidence"
                    ),
                }
                for finding in matching_findings
            ],
        },
    )


def assess_claim_signal(
    result: dict,
    comparison: dict,
    finding_code: str,
    side: str,
) -> dict:

    state = assess_finding_signal(
        result=result,
        comparison=comparison,
        finding_code=finding_code,
        required_metric="faithfulness_score",
        side=side,
    )

    if not state["evidence_available"]:

        return state

    diagnosis = get_diagnosis(result)

    if (
        diagnosis.get(
            "faithfulness_used_for_diagnosis"
        ) is not True
        or diagnosis.get(
            "requires_evaluator_review"
        ) is not False
    ):

        return build_signal_state(
            None,
            reasons=[
                "reliable_claim_diagnosis_unavailable"
            ],
        )

    details = result.get(
        "faithfulness_details"
    )

    if not isinstance(details, dict):

        return build_signal_state(
            None,
            reasons=[
                "claim_details_unavailable"
            ],
        )

    claims = details.get("claims")

    total_claims = details.get(
        "total_claims"
    )

    if (
        not isinstance(claims, list)
        or not claims
        or not isinstance(total_claims, int)
        or isinstance(total_claims, bool)
        or total_claims != len(claims)
    ):

        return build_signal_state(
            None,
            reasons=[
                "claim_details_incomplete"
            ],
        )

    valid_verdicts = {
        "supported",
        "contradicted",
        "not_enough_information",
    }

    for claim in claims:

        if (
            not isinstance(claim, dict)
            or not isinstance(
                claim.get("claim"),
                str,
            )
            or not claim["claim"].strip()
            or claim.get("verdict")
            not in valid_verdicts
        ):

            return build_signal_state(
                None,
                reasons=[
                    "invalid_claim_details"
                ],
            )

    verdict_counts = Counter(
        claim["verdict"]
        for claim in claims
    )

    expected_counts = {
        "supported_claims":
            verdict_counts["supported"],

        "contradicted_claims":
            verdict_counts["contradicted"],

        "unverifiable_claims":
            verdict_counts[
                "not_enough_information"
            ],
    }

    for name, expected in (
        expected_counts.items()
    ):

        actual = details.get(name)

        if (
            not isinstance(actual, int)
            or isinstance(actual, bool)
            or actual != expected
        ):

            return build_signal_state(
                None,
                reasons=[
                    "inconsistent_claim_counts"
                ],
            )

    diagnostic_score, error = (
        get_diagnostic_faithfulness(result)
    )

    expected_score = round(
        verdict_counts["supported"]
        / total_claims,
        4,
    )

    if (
        error
        or diagnostic_score != expected_score
    ):

        return build_signal_state(
            None,
            reasons=[
                "claim_score_inconsistent"
            ],
        )

    verdict = (
        "contradicted"
        if finding_code == "contradicted_claim"
        else "not_enough_information"
    )

    actual_count = verdict_counts[verdict]

    finding_count = state["evidence"][
        "finding_count"
    ]

    if actual_count != finding_count:

        return build_signal_state(
            None,
            reasons=[
                "claim_findings_inconsistent"
            ],
        )

    state["evidence"].update(
        {
            "claim_verdict": verdict,
            "matching_claim_count": actual_count,
            "total_claims": total_claims,
            "diagnostic_faithfulness": (
                diagnostic_score
            ),
            "reliability_status": "provisional",
        }
    )

    return state


def combine_signal_states(
    states: dict,
) -> dict:

    detected = [
        name
        for name, state in states.items()
        if state["detected"] is True
    ]

    unknown = [
        name
        for name, state in states.items()
        if state["detected"] is None
    ]

    evidence = {
        "detected_signals": detected,
        "unknown_signals": unknown,
        "component_states": states,
    }

    if detected:

        return build_signal_state(
            True,
            evidence=evidence,
        )

    if unknown:

        reasons = []

        for name in unknown:

            reasons.extend(
                f"{name}:{reason}"
                for reason in states[name][
                    "reasons"
                ]
            )

        return build_signal_state(
            None,
            reasons=list(
                dict.fromkeys(reasons)
            ),
            evidence=evidence,
        )

    return build_signal_state(
        False,
        evidence=evidence,
    )


def assess_failure_signals(
    result: dict,
    comparison: dict,
    side: str,
) -> dict:

    if side not in (
        "baseline",
        "optimized",
    ):

        raise ValueError(
            "Invalid comparison side"
        )

    expected_id = comparison.get(
        f"{side}_trace_id"
    )

    if result.get("trace_id") != expected_id:

        raise ValueError(
            f"{side.capitalize()} trace "
            "does not match metric comparison"
        )

    low_recall = assess_threshold_signal(
        result,
        comparison,
        "recall_at_k",
        RETRIEVAL_RECALL_THRESHOLD,
        side,
    )

    ranking = assess_threshold_signal(
        result,
        comparison,
        "reciprocal_rank",
        0.5,
        side,
    )

    missing_contexts = assess_finding_signal(
        result,
        comparison,
        "missing_relevant_contexts",
        "recall_at_k",
        side,
    )

    retrieval = combine_signal_states(
        {
            "low_recall": low_recall,
            "missing_relevant_contexts": (
                missing_contexts
            ),
        }
    )

    citation = assess_threshold_signal(
        result,
        comparison,
        "citation_validity",
        1.0,
        side,
    )

    low_faithfulness = assess_threshold_signal(
        result,
        comparison,
        "faithfulness_score",
        FAITHFULNESS_THRESHOLD,
        side,
    )

    unsupported = assess_claim_signal(
        result,
        comparison,
        "unsupported_claim",
        side,
    )

    contradicted = assess_claim_signal(
        result,
        comparison,
        "contradicted_claim",
        side,
    )

    low_semantic = assess_threshold_signal(
        result,
        comparison,
        "semantic_similarity",
        SEMANTIC_SIMILARITY_THRESHOLD,
        side,
    )

    answer_quality = combine_signal_states(
        {
            "low_faithfulness": low_faithfulness,
            "unsupported_claim": unsupported,
            "contradicted_claim": contradicted,
            "low_semantic_similarity": (
                low_semantic
            ),
        }
    )

    return {
        "retrieval_failure": retrieval,
        "retrieval_ranking_issue": ranking,
        "missing_relevant_contexts": (
            missing_contexts
        ),
        "citation_failure": citation,
        "low_faithfulness": low_faithfulness,
        "unsupported_claim": unsupported,
        "contradicted_claim": contradicted,
        "low_semantic_similarity": low_semantic,
        "answer_quality_problem": answer_quality,
    }


def classify_resolution(
    baseline_detected,
    optimized_detected,
) -> str:

    if (
        baseline_detected is None
        or optimized_detected is None
    ):

        return "indeterminate"

    if (
        baseline_detected is True
        and optimized_detected is False
    ):

        return "resolved"

    if (
        baseline_detected is True
        and optimized_detected is True
    ):

        return "persistent"

    if (
        baseline_detected is False
        and optimized_detected is True
    ):

        return "newly_introduced"

    if (
        baseline_detected is False
        and optimized_detected is False
    ):

        return "no_detected_failure"

    raise ValueError(
        "Invalid failure detection state"
    )


def compare_failure_resolution(
    baseline_result: dict,
    optimized_result: dict,
    metric_comparison: dict,
) -> dict:

    baseline_states = assess_failure_signals(
        baseline_result,
        metric_comparison,
        "baseline",
    )

    optimized_states = assess_failure_signals(
        optimized_result,
        metric_comparison,
        "optimized",
    )

    transitions = {}

    for signal in FAILURE_SIGNALS:

        before = baseline_states[signal]

        after = optimized_states[signal]

        status = classify_resolution(
            before["detected"],
            after["detected"],
        )

        transitions[signal] = {
            "signal": signal,
            "component": (
                SIGNAL_COMPONENTS[signal]
            ),
            "status": status,
            "baseline_detected": (
                before["detected"]
            ),
            "optimized_detected": (
                after["detected"]
            ),
            "baseline_evidence": before,
            "optimized_evidence": after,
        }

    counts = Counter(
        transition["status"]
        for transition in transitions.values()
    )

    baseline_diagnosis = get_diagnosis(
        baseline_result
    )

    optimized_diagnosis = get_diagnosis(
        optimized_result
    )

    before_type = baseline_diagnosis.get(
        "failure_type"
    )

    after_type = optimized_diagnosis.get(
        "failure_type"
    )

    return {
        "method": (
            "evidence_aware_failure_resolution"
        ),
        "baseline_trace_id": (
            baseline_result["trace_id"]
        ),
        "optimized_trace_id": (
            optimized_result["trace_id"]
        ),
        "question": metric_comparison.get(
            "question"
        ),
        "signal_count": len(FAILURE_SIGNALS),
        "resolved_count": counts["resolved"],
        "persistent_count": counts["persistent"],
        "newly_introduced_count": (
            counts["newly_introduced"]
        ),
        "no_detected_failure_count": (
            counts["no_detected_failure"]
        ),
        "indeterminate_count": (
            counts["indeterminate"]
        ),
        "resolved_signals": [
            signal
            for signal, item in transitions.items()
            if item["status"] == "resolved"
        ],
        "persistent_signals": [
            signal
            for signal, item in transitions.items()
            if item["status"] == "persistent"
        ],
        "newly_introduced_signals": [
            signal
            for signal, item in transitions.items()
            if item["status"] == "newly_introduced"
        ],
        "indeterminate_signals": [
            signal
            for signal, item in transitions.items()
            if item["status"] == "indeterminate"
        ],
        "diagnosis_transition": {
            "baseline_failure_type": before_type,
            "optimized_failure_type": after_type,
            "classification_changed": (
                before_type != after_type
                if before_type is not None
                and after_type is not None
                else None
            ),
            "interpretation": (
                "A diagnosis category change alone "
                "does not establish failure resolution."
            ),
        },
        "transitions": transitions,
    }


def summarize_failure_resolution(
    pair_resolutions: list[dict],
) -> dict:

    total_count = len(pair_resolutions)

    signal_summary = {}

    for signal in FAILURE_SIGNALS:

        transitions = [
            pair["transitions"][signal]
            for pair in pair_resolutions
        ]

        counts = Counter(
            item["status"]
            for item in transitions
        )

        comparable_count = (
            total_count
            - counts["indeterminate"]
        )

        baseline_detected_count = sum(
            item["baseline_detected"] is True
            for item in transitions
        )

        optimized_detected_count = sum(
            item["optimized_detected"] is True
            for item in transitions
        )

        comparable_baseline_failures = (
            counts["resolved"]
            + counts["persistent"]
        )

        comparable_optimized_failures = (
            counts["persistent"]
            + counts["newly_introduced"]
        )

        comparable_baseline_nonfailures = (
            counts["newly_introduced"]
            + counts["no_detected_failure"]
        )

        unresolved_baseline_failures = sum(
            item["baseline_detected"] is True
            and item["status"] == "indeterminate"
            for item in transitions
        )

        signal_summary[signal] = {
            "component": (
                SIGNAL_COMPONENTS[signal]
            ),
            "total_pair_count": total_count,
            "comparable_pair_count": (
                comparable_count
            ),
            "comparison_coverage": (
                round(
                    comparable_count / total_count,
                    4,
                )
                if total_count
                else None
            ),
            "baseline_detected_count": (
                baseline_detected_count
            ),
            "optimized_detected_count": (
                optimized_detected_count
            ),
            "comparable_baseline_failure_count": (
                comparable_baseline_failures
            ),
            "comparable_optimized_failure_count": (
                comparable_optimized_failures
            ),
            "unassessed_baseline_failure_count": (
                unresolved_baseline_failures
            ),
            "resolved_count": counts["resolved"],
            "persistent_count": (
                counts["persistent"]
            ),
            "newly_introduced_count": (
                counts["newly_introduced"]
            ),
            "no_detected_failure_count": (
                counts["no_detected_failure"]
            ),
            "indeterminate_count": (
                counts["indeterminate"]
            ),
            "resolution_rate": (
                round(
                    counts["resolved"]
                    / comparable_baseline_failures,
                    4,
                )
                if comparable_baseline_failures
                else None
            ),
            "new_failure_rate": (
                round(
                    counts["newly_introduced"]
                    / comparable_baseline_nonfailures,
                    4,
                )
                if comparable_baseline_nonfailures
                else None
            ),
            "net_failure_change": (
                comparable_optimized_failures
                - comparable_baseline_failures
                if comparable_count
                else None
            ),
        }

    return {
        "method": (
            "paired_failure_resolution_summary"
        ),
        "matched_pair_count": total_count,
        "signal_count": len(FAILURE_SIGNALS),
        "pairs_with_resolved_signals": sum(
            pair["resolved_count"] > 0
            for pair in pair_resolutions
        ),
        "pairs_with_persistent_signals": sum(
            pair["persistent_count"] > 0
            for pair in pair_resolutions
        ),
        "pairs_with_new_failures": sum(
            pair["newly_introduced_count"] > 0
            for pair in pair_resolutions
        ),
        "pairs_with_indeterminate_signals": sum(
            pair["indeterminate_count"] > 0
            for pair in pair_resolutions
        ),
        "signals": signal_summary,
        "limitations": [
            (
                "Failure signals are heuristic "
                "and may overlap."
            ),
            (
                "Signal counts must not be interpreted "
                "as counts of independent root causes."
            ),
            (
                "Resolution requires comparable "
                "evidence on both sides."
            ),
            (
                "Claim-level conclusions remain "
                "provisional AI judge assessments."
            ),
            (
                "No detected failure does not prove "
                "that an answer is correct."
            ),
            (
                "Resolution rates exclude "
                "indeterminate transitions."
            ),
            (
                "A diagnosis category change is "
                "not itself a resolved failure."
            ),
            (
                "Observed improvements do not prove "
                "that a particular optimization "
                "caused the change."
            ),
        ],
    }
