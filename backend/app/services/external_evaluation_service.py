
from statistics import mean
from math import isfinite

from app.services.evaluation_service import (
    exact_match,
    citation_validity,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

from app.services.semantic_evaluation_service import (
    semantic_similarity,
)

from app.services.faithfulness_service import (
    evaluate_contextual_faithfulness,
    FaithfulnessError,
)

from app.services.faithfulness_reliability_service import (
    assess_faithfulness_reliability,
)


METRIC_NAMES = (
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "exact_match",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
    "generation_time_seconds",
)


FAITHFULNESS_STATUSES = (
    "provisional",
    "requires_review",
    "not_evaluated",
    "not_applicable",
    "insufficient_evidence",
    "evaluation_failed",
    "unknown",
)


def evaluate_external_trace(
    trace,
    k: int = 3,
    include_semantic: bool = False,
    include_faithfulness: bool = False,
) -> dict:

    if k < 1:
        raise ValueError("k must be at least 1")

    contexts = trace.retrieved_contexts
    relevant_ids = trace.relevant_context_ids
    citation_ids = trace.citation_ids
    reference_answer = trace.reference_answer

    retrieved_ids = (
        [context["id"] for context in contexts]
        if contexts is not None
        else None
    )

    result = {
        "precision_at_k": None,
        "recall_at_k": None,
        "reciprocal_rank": None,
        "exact_match": None,
        "citation_validity": None,
        "semantic_similarity": None,
        "faithfulness_score": None,
        "generation_time_seconds": (
            trace.generation_time_seconds
        ),
        "faithfulness_details": None,
        "evaluation_errors": [],
    }

    if reference_answer is not None:

        result["exact_match"] = exact_match(
            trace.generated_answer,
            reference_answer,
        )

        if (
            include_semantic
            and trace.generated_answer.strip()
            and reference_answer.strip()
        ):

            try:

                result["semantic_similarity"] = (
                    semantic_similarity(
                        trace.generated_answer,
                        reference_answer,
                    )
                )

            except Exception:

                result["evaluation_errors"].append(
                    {
                        "metric": "semantic_similarity",
                        "reason": "Embedding evaluation failed",
                    }
                )

    if retrieved_ids is not None and relevant_ids:

        result["precision_at_k"] = precision_at_k(
            retrieved_ids,
            relevant_ids,
            k,
        )

        result["recall_at_k"] = recall_at_k(
            retrieved_ids,
            relevant_ids,
            k,
        )

        result["reciprocal_rank"] = reciprocal_rank(
            retrieved_ids,
            relevant_ids,
            k,
        )

    if retrieved_ids is not None and citation_ids:

        result["citation_validity"] = citation_validity(
            citation_ids,
            retrieved_ids,
        )

    if include_faithfulness:

        if not trace.generated_answer.strip():

            result["evaluation_errors"].append(
                {
                    "metric": "faithfulness_score",
                    "reason": "Generated answer is empty",
                }
            )

        elif not contexts:

            result["evaluation_errors"].append(
                {
                    "metric": "faithfulness_score",
                    "reason": "Retrieved evidence is unavailable",
                }
            )

        else:

            try:

                details = evaluate_contextual_faithfulness(
                    question=trace.question,
                    generated_answer=trace.generated_answer,
                    retrieved_contexts=contexts,
                )

                result["faithfulness_score"] = (
                    details["faithfulness_score"]
                )

                result["faithfulness_details"] = details

            except FaithfulnessError as error:

                result["evaluation_errors"].append(
                    {
                        "metric": "faithfulness_score",
                        "reason": str(error),
                    }
                )

    result["faithfulness_reliability"] = (
        assess_faithfulness_reliability(
            result,
            requested=include_faithfulness,
        )
    )

    return result


def summarize_external_results(
    results: list[dict],
) -> dict:

    summary = {}

    for metric in METRIC_NAMES:

        values = [
            result[metric]
            for result in results
            if result[metric] is not None
        ]

        summary[metric] = {
            "mean": (
                round(mean(values), 4)
                if values
                else None
            ),
            "evaluated_count": len(values),
            "total_count": len(results),
        }

    return summary


def is_valid_faithfulness_score(value) -> bool:

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value <= 1
        and isfinite(value)
    )


def summarize_faithfulness_reliability(
    results: list[dict],
) -> dict:

    total_count = len(results)

    raw_values = []
    diagnostic_values = []

    excluded_score_count = 0
    requires_review_count = 0
    invalid_raw_score_count = 0
    missing_reliability_count = 0

    status_counts = {
        status: 0
        for status in FAITHFULNESS_STATUSES
    }

    for result in results:

        metrics = result.get("metrics") or {}

        raw_score = metrics.get("faithfulness_score")

        reliability = result.get(
            "faithfulness_reliability"
        )

        valid_raw = is_valid_faithfulness_score(
            raw_score
        )

        if valid_raw:

            raw_values.append(raw_score)

        elif raw_score is not None:

            invalid_raw_score_count += 1

        if not isinstance(reliability, dict):

            missing_reliability_count += 1
            status_counts["unknown"] += 1

            if valid_raw:
                excluded_score_count += 1

            continue

        status = reliability.get("status")

        if (
            not isinstance(status, str)
            or status not in status_counts
        ):
            status = "unknown"

        status_counts[status] += 1

        diagnostic_score = reliability.get(
            "diagnostic_score"
        )

        requires_review = (
            reliability.get("requires_review") is True
            or status in (
                "requires_review",
                "evaluation_failed",
            )
        )

        usable = (
            valid_raw
            and status == "provisional"
            and reliability.get(
                "usable_for_diagnosis"
            ) is True
            and reliability.get(
                "requires_review"
            ) is False
            and is_valid_faithfulness_score(
                diagnostic_score
            )
            and diagnostic_score == raw_score
            and reliability.get("raw_score") == raw_score
        )

        if requires_review:

            requires_review_count += 1

        if usable:

            diagnostic_values.append(
                diagnostic_score
            )

        elif valid_raw:

            excluded_score_count += 1

    raw_count = len(raw_values)

    diagnostic_count = len(diagnostic_values)

    return {
        "raw_mean": (
            round(mean(raw_values), 4)
            if raw_values
            else None
        ),
        "diagnostic_mean": (
            round(mean(diagnostic_values), 4)
            if diagnostic_values
            else None
        ),
        "total_count": total_count,
        "raw_evaluated_count": raw_count,
        "diagnostic_evaluated_count": diagnostic_count,
        "excluded_score_count": excluded_score_count,
        "requires_review_count": requires_review_count,
        "invalid_raw_score_count": invalid_raw_score_count,
        "missing_reliability_count": missing_reliability_count,
        "raw_coverage": (
            round(raw_count / total_count, 4)
            if total_count
            else None
        ),
        "diagnostic_coverage": (
            round(diagnostic_count / total_count, 4)
            if total_count
            else None
        ),
        "review_rate": (
            round(requires_review_count / total_count, 4)
            if total_count
            else None
        ),
        "status_counts": status_counts,
        "limitations": [
            "Raw scores may include unreliable evaluations.",
            "Diagnostic scores are provisional, not verified ground truth.",
            "Excluded scores must not be interpreted as zero.",
            "Diagnostic averages must be interpreted with coverage.",
            "Faithfulness does not establish overall answer correctness.",
            "This summary does not establish deployment readiness.",
        ],
    }
