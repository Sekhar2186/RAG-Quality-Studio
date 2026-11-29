
from copy import deepcopy

from app.services.improvement_advisor_service import (
    generate_improvement_plan,
)

from app.services.metric_advisor_service import (
    generate_metric_recommendations,
)


PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


RELATED_FINDINGS = {
    "low_retrieval_recall": [
        "missing_relevant_contexts",
    ],
    "low_faithfulness": [
        "contradicted_claim",
        "unsupported_claim",
    ],
    "low_semantic_similarity": [
        "reference_answer_mismatch",
    ],
}


MISSING_INPUT_REASONS = {
    "Generated answer is empty",
    "Retrieved evidence is unavailable",
}


def separate_evaluation_errors(
    metrics: dict,
) -> tuple[list[dict], list[dict]]:

    missing_inputs = []
    execution_errors = []

    for error in metrics.get(
        "evaluation_errors"
    ) or []:

        if (
            error.get("metric") == "faithfulness_score"
            and error.get("reason")
            in MISSING_INPUT_REASONS
        ):

            missing_inputs.append(
                deepcopy(error)
            )

        else:

            execution_errors.append(
                deepcopy(error)
            )

    return missing_inputs, execution_errors


def merge_recommendations(primary, secondary):

    merged = deepcopy(primary)

    merged["actions"] = list(dict.fromkeys(
        primary["actions"] + secondary["actions"]
    ))

    merged["evidence"] = (
        deepcopy(primary["evidence"])
        + deepcopy(secondary["evidence"])
    )

    merged["evidence_count"] = len(
        merged["evidence"]
    )

    merged["source_codes"] = list(dict.fromkeys(
        primary["source_codes"]
        + secondary["source_codes"]
    ))

    merged["validation_checks"] = (
        deepcopy(primary["validation_checks"])
        + deepcopy(secondary["validation_checks"])
    )

    if (
        PRIORITY_ORDER[secondary["priority"]]
        < PRIORITY_ORDER[primary["priority"]]
    ):

        merged["priority"] = secondary["priority"]

    return merged


def prepare_recommendation(recommendation):

    result = deepcopy(recommendation)

    result["source_codes"] = [
        result["finding_code"]
    ]

    result["validation_checks"] = [
        deepcopy(result["validation"])
    ]

    return result


def generate_unified_improvement_plan(
    diagnosis: dict,
    metrics: dict,
) -> dict:

    finding_plan = generate_improvement_plan(
        diagnosis,
        metrics,
    )

    metric_plan = generate_metric_recommendations(
        metrics,
        thresholds=diagnosis.get("thresholds"),
    )

    recommendations = {}

    requires_review = (
        finding_plan["requires_evaluator_review"]
        or metric_plan["requires_evaluator_review"]
    )

    for item in finding_plan["recommendations"]:

        prepared = prepare_recommendation(item)

        if (
            requires_review
            and item["finding_code"] in (
                "unsupported_claim",
                "contradicted_claim",
            )
        ):

            prepared["requires_manual_verification"] = True

        recommendations[item["finding_code"]] = prepared

    for item in metric_plan["recommendations"]:

        prepared = prepare_recommendation(item)

        code = item["finding_code"]

        related_codes = RELATED_FINDINGS.get(
            code, []
        )

        matched_code = next(
            (
                related
                for related in related_codes
                if related in recommendations
            ),
            None,
        )

        if matched_code is not None:

            recommendations[matched_code] = (
                merge_recommendations(
                    recommendations[matched_code],
                    prepared,
                )
            )

        else:

            recommendations[code] = prepared

    missing_inputs, execution_errors = (
        separate_evaluation_errors(metrics)
    )

    unavailable = list(dict.fromkeys(
        metric_plan["unavailable_metrics"]
        + [
            error["metric"]
            for error in missing_inputs
        ]
    ))

    if unavailable or missing_inputs:

        coverage_actions = [
            "Identify why metrics are unavailable.",
            "Check whether evaluation was enabled.",
            "Supply relevance labels and references where required.",
            "Do not interpret missing metrics as failed metrics.",
        ]

        coverage_evidence = [
            {
                "unavailable_metrics": unavailable
            }
        ]

        if missing_inputs:

            coverage_evidence.extend(
                deepcopy(missing_inputs)
            )

            for error in missing_inputs:

                reason = error["reason"]

                if reason == "Retrieved evidence is unavailable":

                    coverage_actions.append(
                        "Supply the retrieved contexts "
                        "used by the external RAG system."
                    )

                elif reason == "Generated answer is empty":

                    coverage_actions.append(
                        "Investigate the empty generated "
                        "answer and supply a valid response "
                        "for faithfulness evaluation."
                    )

        recommendations["evaluation_coverage_gap"] = {
            "finding_code": "evaluation_coverage_gap",
            "source_codes": ["evaluation_coverage_gap"],
            "component": "evaluation",
            "priority": "medium",
            "title": "Review evaluation coverage",
            "actions": list(dict.fromkeys(
                coverage_actions
            )),
            "evidence": coverage_evidence,
            "evidence_count": len(
                coverage_evidence
            ),
            "validation": {
                "metric": "evaluation_coverage",
                "current_value": None,
                "target": None,
                "procedure": (
                    "Determine which metrics are applicable "
                    "and evaluate them where possible."
                ),
            },
        }

    if execution_errors:

        recommendations["evaluation_execution_error"] = {
            "finding_code": "evaluation_execution_error",
            "source_codes": ["evaluation_execution_error"],
            "component": "evaluator",
            "priority": "high",
            "title": "Investigate evaluation execution errors",
            "actions": [
                "Inspect the reported evaluation errors.",
                "Check model availability and configuration.",
                "Resolve failed evaluation dependencies.",
                "Re-run the affected evaluation.",
            ],
            "evidence": deepcopy(
                execution_errors
            ),
            "evidence_count": len(
                execution_errors
            ),
            "validation": {
                "metric": "evaluation_error_count",
                "current_value": len(
                    execution_errors
                ),
                "target": 0,
                "procedure": (
                    "Re-run evaluation and confirm that "
                    "applicable metrics complete successfully."
                ),
            },
        }

        requires_review = True

    reliability = metrics.get(
        "faithfulness_reliability"
    )

    if (
        reliability is not None
        and reliability.get("requires_review") is True
        and "numerical_extraction_warning" not in recommendations
        and "evaluation_execution_error" not in recommendations
    ):

        recommendations["faithfulness_reliability_review"] = {
            "finding_code": "faithfulness_reliability_review",
            "source_codes": [
                "faithfulness_reliability_review"
            ],
            "component": "evaluator",
            "priority": "high",
            "title": "Review faithfulness evaluator integrity",
            "actions": [
                "Inspect the reliability assessment and claim extraction.",
                "Verify claim verdicts against the original evidence.",
                "Resolve evaluator issues before relying on the score.",
                "Re-run the affected evaluation.",
            ],
            "evidence": [
                deepcopy(reliability)
            ],
            "evidence_count": 1,
            "validation": {
                "metric": "manual_evaluator_review",
                "current_value": None,
                "target": None,
                "procedure": (
                    "Manually verify evaluator integrity "
                    "and re-evaluate."
                ),
            },
        }

        requires_review = True

    for item in recommendations.values():

        if "validation_checks" not in item:

            item["validation_checks"] = [
                deepcopy(item["validation"])
            ]

    ordered = sorted(
        recommendations.values(),
        key=lambda item: (
            PRIORITY_ORDER[item["priority"]],
            item["finding_code"],
        ),
    )

    return {
        "method": "unified_rule_based_advisor",
        "failure_type": diagnosis.get("failure_type"),
        "recommendation_count": len(ordered),
        "recommendations": ordered,
        "unavailable_metrics": unavailable,
        "unhandled_findings": (
            finding_plan["unhandled_findings"]
        ),
        "requires_evaluator_review": requires_review,
        "missing_input_count": len(
            missing_inputs
        ),
        "execution_error_count": len(
            execution_errors
        ),
        "limitations": [
            "Recommendations are hypotheses, not proven fixes.",
            "AI judge findings require appropriate verification.",
            "Missing metrics may be disabled or not applicable.",
            "Suggested targets do not guarantee readiness.",
            "Actual improvement requires re-evaluation.",
        ],
    }
