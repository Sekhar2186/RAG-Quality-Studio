from app.schemas.readiness import ReadinessPolicy

from app.services.quality_gate_service import (
    extract_readiness_value,
)


def assess_trace_risk(result):

    trace_id = result["trace_id"]

    diagnosis = result.get("diagnosis") or {}

    findings = diagnosis.get("findings")

    valid_findings = isinstance(findings, list)

    findings = findings if valid_findings else []

    finding_codes = {
        finding.get("code")
        for finding in findings
        if isinstance(finding, dict)
        and isinstance(finding.get("code"), str)
    }

    citation_score = extract_readiness_value(
        result,
        "citation_validity",
    )

    faithfulness_score = extract_readiness_value(
        result,
        "faithfulness_score",
    )

    details = result.get(
        "faithfulness_details"
    ) or {}

    reliability = result.get(
        "faithfulness_reliability"
    ) or {}

    critical_failures = []

    risks = []

    citation_assessed = (
        citation_score is not None
    )

    if (
        citation_score is not None
        and citation_score < 1
    ) or "invalid_citations" in finding_codes:

        critical_failures.append(
            "invalid_citations"
        )

    claims = details.get("claims")

    total_claims = details.get("total_claims")

    valid_claim_evidence = (
        faithfulness_score is not None
        and isinstance(claims, list)
        and isinstance(total_claims, int)
        and not isinstance(total_claims, bool)
        and total_claims > 0
        and len(claims) == total_claims
        and all(
            isinstance(claim, dict)
            and claim.get("verdict") in (
                "supported",
                "contradicted",
                "not_enough_information",
            )
            for claim in claims
        )
    )

    if valid_claim_evidence:

        supported = sum(
            claim["verdict"] == "supported"
            for claim in claims
        )

        contradicted = sum(
            claim["verdict"] == "contradicted"
            for claim in claims
        )

        unsupported = sum(
            claim["verdict"] == "not_enough_information"
            for claim in claims
        )

        valid_claim_evidence = (
            round(supported / total_claims, 4)
            == faithfulness_score
            and details.get("supported_claims")
            == supported
            and details.get("contradicted_claims")
            == contradicted
            and details.get("unverifiable_claims")
            == unsupported
        )

        if valid_claim_evidence:

            if contradicted:

                critical_failures.append(
                    "contradicted_claim"
                )

            if unsupported:

                risks.append(
                    "unsupported_claim"
                )

    if not valid_claim_evidence:

        risks.append(
            "claim_verification_unavailable"
        )

    if not citation_assessed:

        risks.append(
            "citation_verification_unavailable"
        )

    if "missing_relevant_contexts" in finding_codes:

        risks.append(
            "missing_relevant_contexts"
        )

    if "reference_answer_mismatch" in finding_codes:

        risks.append(
            "reference_answer_mismatch"
        )

    requires_evaluator_review = (
        reliability.get("requires_review") is True
        or reliability.get("status") in (
            "requires_review",
            "evaluation_failed",
        )
        or diagnosis.get("requires_evaluator_review")
        is True
    )

    if requires_evaluator_review:

        risks.append(
            "evaluator_review_required"
        )

    errors = result.get("evaluation_errors") or []

    missing_input_reasons = {
        "Generated answer is empty",
        "Retrieved evidence is unavailable",
    }

    execution_errors = [
        error
        for error in errors
        if isinstance(error, dict)
        and error.get("reason")
        not in missing_input_reasons
    ]

    if execution_errors:

        risks.append(
            "evaluation_execution_error"
        )

    fully_assessed = (
        citation_assessed
        and valid_claim_evidence
    )

    severity = (
        "critical"
        if critical_failures
        else "high"
        if requires_evaluator_review or execution_errors
        else "moderate"
        if risks
        else "no_detected_risk"
    )

    return {
        "trace_id": trace_id,
        "question": result.get("question"),
        "severity": severity,
        "critical_failures": sorted(
            set(critical_failures)
        ),
        "risks": sorted(set(risks)),
        "citation_assessed": citation_assessed,
        "claim_verification_assessed": (
            valid_claim_evidence
        ),
        "critical_failure_assessment_complete": (
            fully_assessed
        ),
        "requires_evaluator_review": (
            requires_evaluator_review
        ),
        "execution_error_count": len(
            execution_errors
        ),
    }


def assess_readiness_risks(
    results: list[dict],
    policy: ReadinessPolicy,
):

    assessments = [
        assess_trace_risk(result)
        for result in results
    ]

    total = len(assessments)

    critical = [
        item
        for item in assessments
        if item["critical_failures"]
    ]

    fully_assessed = [
        item
        for item in assessments
        if item[
            "critical_failure_assessment_complete"
        ]
    ]

    reviews = [
        item
        for item in assessments
        if item["requires_evaluator_review"]
    ]

    execution_errors = [
        item
        for item in assessments
        if item["execution_error_count"] > 0
    ]

    unresolved_risks = [
        item
        for item in assessments
        if item["risks"]
    ]

    critical_rate = (
        len(critical) / total
        if total
        else None
    )

    review_rate = (
        len(reviews) / total
        if total
        else None
    )

    execution_error_rate = (
        len(execution_errors) / total
        if total
        else None
    )

    coverage = (
        len(fully_assessed) / total
        if total
        else 0.0
    )

    blockers = []

    evidence_gaps = []

    if (
        critical_rate is not None
        and critical_rate
        > policy.maximum_critical_failure_rate
    ):

        blockers.append(
            "critical_failure_rate_exceeded"
        )

    if (
        review_rate is not None
        and review_rate
        > policy.maximum_evaluator_review_rate
    ):

        blockers.append(
            "evaluator_review_rate_exceeded"
        )

    if (
        execution_error_rate is not None
        and execution_error_rate
        > policy.maximum_execution_error_rate
    ):

        blockers.append(
            "evaluation_execution_error_rate_exceeded"
        )

    if (
        coverage
        < policy.minimum_critical_failure_coverage
    ):

        evidence_gaps.append(
            "insufficient_critical_failure_coverage"
        )

    failure_counts = {}

    for item in critical:

        for code in item["critical_failures"]:

            failure_counts[code] = (
                failure_counts.get(code, 0) + 1
            )

    return {
        "method": "evidence_aware_readiness_risk_assessment",
        "risk_profile": policy.risk_profile,
        "trace_count": total,
        "critical_failure_trace_count": len(
            critical
        ),
        "critical_failure_trace_ids": [
            item["trace_id"]
            for item in critical
        ],
        "critical_failure_counts": failure_counts,
        "critical_failure_rate": (
            round(critical_rate, 6)
            if critical_rate is not None
            else None
        ),
        "critical_failure_coverage": round(
            coverage,
            6,
        ),
        "fully_assessed_trace_count": len(
            fully_assessed
        ),
        "unassessed_trace_count": (
            total - len(fully_assessed)
        ),
        "evaluator_review_trace_count": len(
            reviews
        ),
        "evaluator_review_trace_ids": [
            item["trace_id"]
            for item in reviews
        ],
        "evaluator_review_rate": (
            round(review_rate, 6)
            if review_rate is not None
            else None
        ),
        "execution_error_trace_count": len(
            execution_errors
        ),
        "execution_error_rate": (
            round(execution_error_rate, 6)
            if execution_error_rate is not None
            else None
        ),
        "unresolved_risk_trace_count": len(
            unresolved_risks
        ),
        "blocking_reasons": blockers,
        "evidence_gaps": evidence_gaps,
        "trace_assessments": assessments,
        "limitations": [
            "Detected critical failures are policy-defined quality failures.",
            "Observed failure rates are not population risk estimates.",
            "Incomplete assessments can conceal additional failures.",
            "Automated contradiction judgments remain provisional.",
            "Application-specific safety risks are not comprehensively assessed.",
        ],
    }