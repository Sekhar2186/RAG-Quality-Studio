from app.schemas.readiness import ReadinessPolicy


def generate_readiness_verdict(
    quality_gates: dict,
    evidence: dict,
    risks: dict,
    policy: ReadinessPolicy,
):

    quality_blockers = [
        f"mandatory_quality_gate_failed:{metric}"
        for metric in quality_gates[
            "failed_mandatory_metrics"
        ]
    ]

    risk_blockers = risks["blocking_reasons"]

    evidence_blockers = list(
        dict.fromkeys(
            evidence["blocking_reasons"]
            + risks["evidence_gaps"]
        )
    )

    blockers = list(
        dict.fromkeys(
            quality_blockers + risk_blockers
        )
    )

    conditions = []

    if policy.require_human_review:

        conditions.append(
            "independent_human_review_pending"
        )

    if risks["evaluator_review_trace_count"]:

        conditions.append(
            "evaluator_review_pending"
        )

    if risks["critical_failure_trace_count"]:

        conditions.append(
            "residual_critical_failures_detected"
        )

    if risks["unresolved_risk_trace_count"]:

        conditions.append(
            "residual_quality_risks_detected"
        )

    if quality_gates["optional_metric_warnings"]:

        conditions.append(
            "optional_quality_requirements_not_satisfied"
        )

    if blockers:

        verdict = "not_ready"

        explanation = (
            "One or more mandatory quality or "
            "risk requirements failed."
        )

    elif evidence_blockers:

        verdict = "insufficient_evidence"

        explanation = (
            "Available evaluation evidence is "
            "insufficient for a readiness decision."
        )

    elif conditions:

        verdict = "conditionally_ready"

        explanation = (
            "Mandatory assessed requirements passed, "
            "but review or risk conditions remain."
        )

    else:

        verdict = "ready_under_assessed_policy"

        explanation = (
            "All assessed mandatory requirements "
            "passed and no configured review "
            "conditions remain."
        )

    actions = []

    for metric in quality_gates[
        "failed_mandatory_metrics"
    ]:

        actions.append({
            "priority": "high",
            "code": f"improve_metric:{metric}",
            "action": (
                f"Improve {metric} and repeat evaluation."
            ),
        })

    for metric in quality_gates[
        "insufficient_mandatory_metrics"
    ]:

        actions.append({
            "priority": "high",
            "code": f"increase_coverage:{metric}",
            "action": (
                f"Obtain sufficient usable "
                f"evaluation results for {metric}."
            ),
        })

    if evidence["additional_traces_required"]:

        actions.append({
            "priority": "high",
            "code": "increase_benchmark_size",
            "action": (
                "Evaluate at least "
                f"{evidence['additional_traces_required']} "
                "additional traces."
            ),
        })

    if evidence["additional_unique_questions_required"]:

        actions.append({
            "priority": "high",
            "code": "increase_unique_questions",
            "action": (
                "Include at least "
                f"{evidence['additional_unique_questions_required']} "
                "additional distinct questions."
            ),
        })

    if risks["critical_failure_trace_count"]:

        actions.append({
            "priority": "high",
            "code": "resolve_critical_failures",
            "action": (
                "Investigate detected critical failures "
                "and repeat the assessment."
            ),
            "trace_ids": (
                risks["critical_failure_trace_ids"]
            ),
        })

    if risks["evaluator_review_trace_count"]:

        actions.append({
            "priority": "high",
            "code": "review_evaluator_results",
            "action": (
                "Manually inspect unreliable "
                "evaluator outputs."
            ),
            "trace_ids": (
                risks["evaluator_review_trace_ids"]
            ),
        })

    if risks["execution_error_trace_count"]:

        actions.append({
            "priority": "high",
            "code": "resolve_evaluation_errors",
            "action": (
                "Resolve evaluation execution errors "
                "and rerun affected traces."
            ),
        })

    if risks["evidence_gaps"]:

        actions.append({
            "priority": "high",
            "code": "complete_critical_failure_assessment",
            "action": (
                "Increase citation and reliable "
                "claim-verification coverage."
            ),
        })

    if (
        "insufficient_diagnosis_coverage"
        in evidence["blocking_reasons"]
    ):

        actions.append({
            "priority": "high",
            "code": "increase_diagnosis_coverage",
            "action": (
                "Complete failure diagnosis for "
                "additional evaluation traces."
            ),
        })

    if policy.require_human_review:

        actions.append({
            "priority": "medium",
            "code": "independent_human_review",
            "action": (
                "Obtain independent human validation "
                "before making a release decision."
            ),
        })

    if risks["unresolved_risk_trace_count"]:

        actions.append({
            "priority": "medium",
            "code": "inspect_residual_risks",
            "action": (
                "Inspect residual risks and the "
                "existing improvement recommendations."
            ),
        })

    if quality_gates["optional_metric_warnings"]:

        actions.append({
            "priority": "medium",
            "code": "review_optional_metrics",
            "action": (
                "Review optional quality requirements "
                "that were not satisfied."
            ),
        })

    return {
        "method": "policy_driven_readiness_verdict",
        "readiness_verdict": verdict,
        "explanation": explanation,
        "quality_gates_passed": quality_gates[
            "all_mandatory_gates_passed"
        ],
        "evidence_sufficient": (
            not evidence_blockers
        ),
        "blocking_reasons": blockers,
        "evidence_blocking_reasons": (
            evidence_blockers
        ),
        "remaining_conditions": conditions,
        "recommended_actions": actions,
        "human_review_verified": False,
        "deployment_authorized": False,
        "production_safety_certified": False,
        "limitations": [
            "Readiness applies only to the assessed policy.",
            "Automated assessment is not deployment authorization.",
            "Benchmark representativeness has not been established.",
            "Security, privacy and operational safety require separate assessment.",
            "Faithfulness judgments remain provisional.",
        ],
    }