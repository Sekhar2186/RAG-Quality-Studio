
from copy import deepcopy


ACTION_RULES = {
    "missing_relevant_contexts": {
        "component": "retrieval",
        "priority": "high",
        "title": "Improve retrieval coverage",
        "actions": [
            "Check whether missing documents are indexed.",
            "Inspect chunk size and chunk overlap.",
            "Compare vector search with hybrid search.",
            "Experiment with retrieval top-k.",
        ],
        "validation": {
            "metric": "recall_at_k",
            "target": 1.0,
            "procedure": (
                "Re-run labeled retrieval queries and "
                "compare recall, precision and latency."
            ),
        },
    },
    "invalid_citations": {
        "component": "citation",
        "priority": "high",
        "title": "Implement citation validation",
        "actions": [
            "Assign stable IDs to retrieved contexts.",
            "Restrict citations to retrieved context IDs.",
            "Validate citation IDs before returning answers.",
            "Reject or regenerate invalid citations.",
        ],
        "validation": {
            "metric": "citation_validity",
            "target": 1.0,
            "procedure": (
                "Re-evaluate citation IDs and manually "
                "check whether cited passages support claims."
            ),
        },
    },
    "contradicted_claim": {
        "component": "generation",
        "priority": "high",
        "title": "Investigate contradicted claims",
        "actions": [
            "Manually verify the judge's contradiction verdict.",
            "Inspect conflicting retrieved passages.",
            "Check source freshness and authority.",
            "Require answers to follow verified evidence.",
        ],
        "validation": {
            "metric": "contradicted_claims",
            "target": 0,
            "procedure": (
                "Re-run affected questions and manually "
                "verify claims against retrieved evidence."
            ),
        },
    },
    "unsupported_claim": {
        "component": "generation",
        "priority": "medium",
        "title": "Strengthen evidence grounding",
        "actions": [
            "Manually verify the unsupported claim.",
            "Check whether required evidence was retrieved.",
            "Instruct the model to use supplied evidence only.",
            "Require abstention when evidence is insufficient.",
            "Test questions containing unsupported details.",
        ],
        "suggested_prompt": (
            "Answer the question using only the supplied "
            "context. Do not introduce factual details that "
            "are unsupported by the evidence. If information "
            "is missing, explicitly acknowledge that it "
            "cannot be established from the supplied context."
        ),
        "validation": {
            "metric": "faithfulness_score",
            "target": 1.0,
            "procedure": (
                "Re-evaluate affected questions and unseen "
                "questions. Check grounding and answer "
                "completeness through manual review."
            ),
        },
    },
    "reference_answer_mismatch": {
        "component": "answer_quality",
        "priority": "low",
        "title": "Review answer relevance",
        "actions": [
            "Compare the generated and reference answers.",
            "Check whether the reference answer is complete.",
            "Distinguish valid paraphrases from factual errors.",
            "Check whether the answer addresses the question.",
        ],
        "validation": {
            "metric": "manual_answer_review",
            "target": None,
            "procedure": (
                "Review factual correctness, relevance "
                "and completeness. Do not require exact "
                "wording when paraphrases are acceptable."
            ),
        },
    },
    "numerical_extraction_warning": {
        "component": "evaluator",
        "priority": "high",
        "title": "Review numerical extraction integrity",
        "actions": [
            "Compare the original answer with extracted claims.",
            "Inspect missing and introduced numerical values.",
            "Check for valid unit conversions or calculations.",
            "Resolve the discrepancy before relying on the score.",
        ],
        "validation": {
            "metric": "manual_extraction_review",
            "target": None,
            "procedure": (
                "Confirm that extracted claims preserve "
                "the original answer's numerical meaning."
            ),
        },
    },
}


PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


def generate_improvement_plan(
    diagnosis: dict,
    metrics: dict,
) -> dict:

    reliability = metrics.get("faithfulness_reliability")

    blocked = reliability is not None and (
        reliability.get("usable_for_diagnosis") is not True
        or reliability.get("requires_review") is True
    )

    grouped_evidence = {}
    unhandled_findings = []

    for finding in diagnosis.get("findings", []):

        code = finding.get("code")

        if blocked and code in (
            "contradicted_claim",
            "unsupported_claim",
        ):
            continue

        if code not in ACTION_RULES:

            if code not in unhandled_findings:
                unhandled_findings.append(code)

            continue

        grouped_evidence.setdefault(code, []).append(
            deepcopy(finding.get("evidence", {}))
        )

    details = metrics.get("faithfulness_details") or {}
    numerical_audit = details.get("numerical_audit") or {}

    if numerical_audit.get("requires_review") is True:

        grouped_evidence.setdefault(
            "numerical_extraction_warning", []
        ).append(deepcopy(numerical_audit))

    recommendations = []

    for code, evidence in grouped_evidence.items():

        recommendation = deepcopy(ACTION_RULES[code])

        recommendation["finding_code"] = code
        recommendation["evidence"] = evidence
        recommendation["evidence_count"] = len(evidence)

        metric_name = recommendation["validation"]["metric"]

        if metric_name == "contradicted_claims":

            current_value = details.get(metric_name)

        elif (
            metric_name == "faithfulness_score"
            and reliability is not None
        ):

            current_value = reliability.get(
                "diagnostic_score"
            )

        else:

            current_value = metrics.get(metric_name)

        recommendation["validation"]["current_value"] = (
            current_value
        )

        recommendations.append(recommendation)

    recommendations.sort(
        key=lambda item: (
            PRIORITY_ORDER[item["priority"]],
            item["finding_code"],
        )
    )

    return {
        "method": "rule_based_improvement_advisor",
        "failure_type": diagnosis.get("failure_type"),
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "unhandled_findings": unhandled_findings,
        "requires_evaluator_review": (
            numerical_audit.get("requires_review") is True
            or (
                reliability is not None
                and reliability.get("requires_review") is True
            )
        ),
        "limitations": [
            "Recommendations are hypotheses, not proven fixes.",
            "AI judge findings may require manual verification.",
            "Targets are suggested test-case acceptance criteria.",
            "An empty improvement plan does not establish readiness.",
            "Metric-only diagnosis signals are not yet covered.",
            "Actual improvements must be measured by re-evaluation.",
        ],
    }
