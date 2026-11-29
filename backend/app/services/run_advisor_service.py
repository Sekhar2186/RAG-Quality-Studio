
from copy import deepcopy
from collections import Counter
import json


PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


RECOMMENDATION_GROUPS = {
    "missing_relevant_contexts": "retrieval_coverage",
    "low_retrieval_recall": "retrieval_coverage",
    "poor_retrieval_ranking": "retrieval_ranking",

    "invalid_citations": "citation_validation",

    "unsupported_claim": "evidence_grounding",
    "low_faithfulness": "evidence_grounding",
    "contradicted_claim": "contradicted_claims",

    "reference_answer_mismatch": "answer_relevance",
    "low_semantic_similarity": "answer_relevance",

    "numerical_extraction_warning": "numerical_integrity",
    "faithfulness_reliability_review": "evaluator_integrity",
    "evaluation_execution_error": "evaluator_execution",

    "evaluation_coverage_gap": "evaluation_coverage",
}


GROUP_TITLES = {
    "retrieval_coverage": "Improve retrieval coverage",
    "retrieval_ranking": "Improve retrieval ranking",
    "citation_validation": "Implement citation validation",
    "evidence_grounding": "Strengthen evidence grounding",
    "contradicted_claims": "Investigate contradicted claims",
    "answer_relevance": "Review answer relevance",
    "numerical_integrity": "Review numerical extraction integrity",
    "evaluator_integrity": "Review faithfulness evaluator integrity",
    "evaluator_execution": "Investigate evaluation execution errors",
    "evaluation_coverage": "Review evaluation coverage",
}


ACTION_ALIASES = {
    "compare the generated and reference answers":
        "compare generated and reference answers",

    "compare generated and reference answers":
        "compare generated and reference answers",
}


def normalize_action(action: str) -> str:

    normalized = " ".join(
        action.casefold().split()
    ).rstrip(".!?")

    return ACTION_ALIASES.get(
        normalized,
        normalized,
    )


def unique_actions(actions: list[str]) -> list[str]:

    seen = set()
    result = []

    for action in actions:

        normalized = normalize_action(action)

        if normalized and normalized not in seen:

            seen.add(normalized)
            result.append(action)

    return result


def unique_records(records: list[dict]) -> list[dict]:

    seen = set()
    result = []

    for record in records:

        key = json.dumps(
            record,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )

        if key not in seen:

            seen.add(key)
            result.append(deepcopy(record))

    return result


def create_group(
    group_code: str,
    recommendation: dict,
) -> dict:

    return {
        "group_code": group_code,
        "title": GROUP_TITLES.get(
            group_code,
            recommendation["title"],
        ),
        "component": recommendation["component"],
        "priority": recommendation["priority"],
        "trace_ids": set(),
        "source_codes": set(),
        "recommendation_count": 0,
        "actions": [],
        "evidence": [],
        "validation_checks": [],
        "suggested_prompts": [],
        "requires_manual_verification": False,
    }


def recommendation_section(component: str) -> str:

    if component == "evaluator":

        return "evaluator_improvements"

    if component == "evaluation":

        return "evaluation_improvements"

    return "rag_improvements"


def add_recommendation(
    group: dict,
    recommendation: dict,
    trace_id: int,
    question: str,
):

    group["trace_ids"].add(trace_id)

    group["recommendation_count"] += 1

    group["source_codes"].update(
        recommendation.get(
            "source_codes",
            [recommendation["finding_code"]],
        )
    )

    if (
        PRIORITY_ORDER[recommendation["priority"]]
        < PRIORITY_ORDER[group["priority"]]
    ):

        group["priority"] = recommendation["priority"]

    group["actions"].extend(
        recommendation.get("actions", [])
    )

    for evidence in recommendation.get("evidence", []):

        group["evidence"].append(
            {
                "trace_id": trace_id,
                "question": question,
                "finding_code": recommendation["finding_code"],
                "evidence": deepcopy(evidence),
            }
        )

    validation_checks = recommendation.get(
        "validation_checks"
    )

    if validation_checks is None:

        validation = recommendation.get("validation")

        validation_checks = (
            [validation]
            if validation is not None
            else []
        )

    for validation in validation_checks:

        group["validation_checks"].append(
            {
                "trace_id": trace_id,
                **deepcopy(validation),
            }
        )

    suggested_prompt = recommendation.get(
        "suggested_prompt"
    )

    if suggested_prompt:

        group["suggested_prompts"].append(
            suggested_prompt
        )

    if recommendation.get(
        "requires_manual_verification"
    ) is True:

        group["requires_manual_verification"] = True


def finalize_group(
    group: dict,
    total_count: int,
    advised_count: int,
) -> dict:

    affected_count = len(group["trace_ids"])

    evidence = unique_records(
        group["evidence"]
    )

    validation_checks = unique_records(
        group["validation_checks"]
    )

    return {
        "group_code": group["group_code"],
        "title": group["title"],
        "component": group["component"],
        "priority": group["priority"],

        "affected_trace_count": affected_count,

        "affected_trace_rate": (
            round(affected_count / total_count, 4)
            if total_count
            else None
        ),

        "advised_trace_rate": (
            round(affected_count / advised_count, 4)
            if advised_count
            else None
        ),

        "affected_trace_ids": sorted(
            group["trace_ids"]
        ),

        "recommendation_count": (
            group["recommendation_count"]
        ),

        "source_codes": sorted(
            group["source_codes"]
        ),

        "actions": unique_actions(
            group["actions"]
        ),

        "evidence": evidence,
        "evidence_count": len(evidence),

        "validation_checks": validation_checks,

        "validation_check_count": len(
            validation_checks
        ),

        "suggested_prompts": list(dict.fromkeys(
            group["suggested_prompts"]
        )),

        "requires_manual_verification": (
            group["requires_manual_verification"]
        ),
    }


def generate_run_improvement_plan(
    results: list[dict],
) -> dict:

    if not isinstance(results, list):

        raise ValueError(
            "Results must be a list"
        )

    total_count = len(results)

    groups = {}

    seen_trace_ids = set()

    advised_trace_ids = set()
    affected_trace_ids = set()
    evaluator_review_trace_ids = set()

    section_trace_ids = {
        "rag_improvements": set(),
        "evaluator_improvements": set(),
        "evaluation_improvements": set(),
    }

    failure_types = Counter()
    unavailable_metrics = Counter()
    unhandled_findings = Counter()

    total_recommendations = 0

    for result in results:

        trace_id = result.get("trace_id")

        if (
            not isinstance(trace_id, int)
            or isinstance(trace_id, bool)
            or trace_id <= 0
        ):

            raise ValueError(
                "Every result must have a positive integer trace ID"
            )

        if trace_id in seen_trace_ids:

            raise ValueError(
                f"Duplicate trace ID: {trace_id}"
            )

        seen_trace_ids.add(trace_id)

        question = result.get("question", "")

        plan = result.get("improvement_plan")

        if plan is None:

            continue

        advised_trace_ids.add(trace_id)

        failure_type = plan.get("failure_type")

        if failure_type is not None:

            failure_types[failure_type] += 1

        if plan.get(
            "requires_evaluator_review"
        ) is True:

            evaluator_review_trace_ids.add(trace_id)

        unavailable_metrics.update(
            set(plan.get("unavailable_metrics", []))
        )

        unhandled_findings.update(
            set(plan.get("unhandled_findings", []))
        )

        recommendations = plan.get(
            "recommendations",
            [],
        )

        for recommendation in recommendations:

            code = recommendation["finding_code"]

            group_code = RECOMMENDATION_GROUPS.get(
                code,
                code,
            )

            component = recommendation["component"]

            section = recommendation_section(
                component
            )

            group_key = (
                section,
                component,
                group_code,
            )

            if group_key not in groups:

                groups[group_key] = create_group(
                    group_code,
                    recommendation,
                )

            add_recommendation(
                groups[group_key],
                recommendation,
                trace_id,
                question,
            )

            affected_trace_ids.add(trace_id)

            section_trace_ids[section].add(
                trace_id
            )

            total_recommendations += 1

    advised_count = len(advised_trace_ids)

    sections = {
        "rag_improvements": [],
        "evaluator_improvements": [],
        "evaluation_improvements": [],
    }

    for group_key, group in groups.items():

        section = group_key[0]

        sections[section].append(
            finalize_group(
                group,
                total_count,
                advised_count,
            )
        )

    for recommendations in sections.values():

        recommendations.sort(
            key=lambda item: (
                PRIORITY_ORDER[item["priority"]],
                -item["affected_trace_count"],
                item["group_code"],
                item["component"],
            )
        )

    priority_counts = {
        "high": 0,
        "medium": 0,
        "low": 0,
    }

    for recommendations in sections.values():

        for recommendation in recommendations:

            priority_counts[
                recommendation["priority"]
            ] += 1

    return {
        "method": "run_level_rule_based_advisor",

        "total_trace_count": total_count,

        "advised_trace_count": advised_count,

        "missing_plan_count": (
            total_count - advised_count
        ),

        "advice_coverage": (
            round(advised_count / total_count, 4)
            if total_count
            else None
        ),

        "affected_trace_count": len(
            affected_trace_ids
        ),

        "unaffected_advised_trace_count": len(
            advised_trace_ids - affected_trace_ids
        ),

        "rag_affected_trace_count": len(
            section_trace_ids["rag_improvements"]
        ),

        "evaluator_affected_trace_count": len(
            section_trace_ids["evaluator_improvements"]
        ),

        "evaluation_affected_trace_count": len(
            section_trace_ids["evaluation_improvements"]
        ),

        "total_recommendation_count": (
            total_recommendations
        ),

        "unique_improvement_count": len(groups),

        "priority_counts": priority_counts,

        "failure_types": dict(
            sorted(failure_types.items())
        ),

        "unavailable_metric_counts": dict(
            sorted(unavailable_metrics.items())
        ),

        "unhandled_finding_counts": dict(
            sorted(
                unhandled_findings.items(),
                key=lambda item: str(item[0]),
            )
        ),

        "requires_evaluator_review": bool(
            evaluator_review_trace_ids
        ),

        "evaluator_review_trace_count": len(
            evaluator_review_trace_ids
        ),

        "evaluator_review_trace_ids": sorted(
            evaluator_review_trace_ids
        ),

        **sections,

        "prioritization_method": (
            "Priority first, affected trace count second, "
            "group code and component as tie-breakers."
        ),

        "limitations": [
            "Recommendations are improvement hypotheses, not proven fixes.",
            "Affected trace frequency measures prevalence, not business impact.",
            "A trace may belong to multiple improvement groups.",
            "Missing improvement plans do not establish healthy responses.",
            "Unavailable metrics do not establish RAG failures.",
            "Evaluator issues must be distinguished from RAG issues.",
            "Validation targets require re-evaluation.",
            "This improvement plan does not establish deployment readiness.",
        ],
    }
