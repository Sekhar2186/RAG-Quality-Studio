
from app.services.diagnosis_service import (
    RETRIEVAL_RECALL_THRESHOLD,
    SEMANTIC_SIMILARITY_THRESHOLD,
    FAITHFULNESS_THRESHOLD,
)


METRIC_RULES = {
    "recall_at_k": {
        "threshold": RETRIEVAL_RECALL_THRESHOLD,
        "code": "low_retrieval_recall",
        "component": "retrieval",
        "priority": "high",
        "title": "Improve retrieval coverage",
        "actions": [
            "Inspect missing relevant documents.",
            "Verify document indexing and chunking.",
            "Experiment with retrieval top-k.",
            "Compare dense and hybrid retrieval.",
        ],
        "target": 1.0,
        "procedure": (
            "Re-evaluate labeled queries using the same "
            "dataset and compare recall, precision and latency."
        ),
    },
    "reciprocal_rank": {
        "threshold": 0.5,
        "code": "poor_retrieval_ranking",
        "component": "retrieval",
        "priority": "medium",
        "title": "Improve retrieval ranking",
        "actions": [
            "Inspect the positions of relevant contexts.",
            "Evaluate embedding model suitability.",
            "Experiment with a reranking model.",
            "Compare ranking before and after reranking.",
        ],
        "target": 1.0,
        "procedure": (
            "Compare reciprocal rank across the same "
            "labeled queries and retrieval cutoff."
        ),
    },
    "semantic_similarity": {
        "threshold": SEMANTIC_SIMILARITY_THRESHOLD,
        "code": "low_semantic_similarity",
        "component": "answer_quality",
        "priority": "medium",
        "title": "Investigate answer relevance",
        "actions": [
            "Compare generated and reference answers.",
            "Check for missing or irrelevant information.",
            "Verify reference answer quality.",
            "Review factual correctness manually.",
        ],
        "target": SEMANTIC_SIMILARITY_THRESHOLD,
        "procedure": (
            "Re-evaluate semantic similarity and manually "
            "check correctness, relevance and completeness."
        ),
    },
    "faithfulness_score": {
        "threshold": FAITHFULNESS_THRESHOLD,
        "code": "low_faithfulness",
        "component": "generation",
        "priority": "high",
        "title": "Investigate evidence grounding",
        "actions": [
            "Verify the AI judge's claim assessments.",
            "Inspect retrieval coverage.",
            "Review unsupported and contradicted claims.",
            "Strengthen evidence-grounding instructions.",
        ],
        "target": 1.0,
        "procedure": (
            "Re-evaluate faithfulness and manually verify "
            "claim extraction and evidence support."
        ),
    },
}


def generate_metric_recommendations(
    metrics: dict,
    thresholds: dict | None = None,
) -> dict:

    if not isinstance(metrics, dict):
        raise ValueError("Metrics must be a dictionary.")

    thresholds = thresholds or {}

    threshold_keys = {
        "recall_at_k": "recall_at_k",
        "semantic_similarity": "semantic_similarity",
        "faithfulness_score": "faithfulness",
        "reciprocal_rank": "reciprocal_rank",
    }

    recommendations = []
    unavailable_metrics = []

    details = metrics.get("faithfulness_details") or {}
    audit = details.get("numerical_audit") or {}

    reliability = metrics.get("faithfulness_reliability")

    requires_review = (
        audit.get("requires_review") is True
        or (
            reliability is not None
            and reliability.get("requires_review") is True
        )
    )

    for metric_name, rule in METRIC_RULES.items():

        value = metrics.get(metric_name)

        if (
            metric_name == "faithfulness_score"
            and reliability is not None
        ):

            if (
                reliability.get("usable_for_diagnosis")
                is not True
                or requires_review
            ):

                unavailable_metrics.append(metric_name)
                continue

            value = reliability.get("diagnostic_score")

        if value is None:

            unavailable_metrics.append(metric_name)
            continue

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 0 <= value <= 1
        ):

            raise ValueError(
                f"Invalid metric value: {metric_name}"
            )

        threshold = thresholds.get(
            threshold_keys[metric_name],
            rule["threshold"],
        )

        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not 0 <= threshold <= 1
        ):

            raise ValueError(
                f"Invalid threshold: {metric_name}"
            )

        if value >= threshold:
            continue

        if (
            metric_name == "faithfulness_score"
            and requires_review
        ):
            continue

        recommendations.append({
            "finding_code": rule["code"],
            "component": rule["component"],
            "priority": rule["priority"],
            "title": rule["title"],
            "actions": list(rule["actions"]),
            "evidence": [{
                "metric": metric_name,
                "observed_value": value,
                "threshold": threshold,
            }],
            "evidence_count": 1,
            "validation": {
                "metric": metric_name,
                "current_value": value,
                "target": max(rule["target"], threshold),
                "procedure": rule["procedure"],
            },
        })

    priority_order = {
        "high": 0,
        "medium": 1,
        "low": 2,
    }

    recommendations.sort(
        key=lambda item: (
            priority_order[item["priority"]],
            item["finding_code"],
        )
    )

    return {
        "method": "metric_based_advisor",
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "unavailable_metrics": unavailable_metrics,
        "requires_evaluator_review": requires_review,
    }
