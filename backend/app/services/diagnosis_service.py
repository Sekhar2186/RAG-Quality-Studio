
from typing import Any


RETRIEVAL_RECALL_THRESHOLD = 0.5
SEMANTIC_SIMILARITY_THRESHOLD = 0.75
FAITHFULNESS_THRESHOLD = 0.8


def diagnose_rag_failure(
    recall_at_k: float | None,
    reciprocal_rank: float | None,
    semantic_similarity: float | None,
    faithfulness_score: float | None,
    contradicted_claims: int = 0,
    unverifiable_claims: int = 0,
    required_relevant_count: int | None = None,
    retrieved_relevant_count: int | None = None,
    missing_relevant_ids: list[str] | None = None,
    unanswerable: bool | None = None,
    recall_threshold: float = RETRIEVAL_RECALL_THRESHOLD,
    citation_validity: float | None = None,
    abstention_status: str | None = None,
) -> dict[str, Any]:
    """
    Diagnose possible RAG failures using
    retrieval and answer-quality metrics.

    These are heuristic classifications,
    not definitive correctness judgments.
    """

    signals = []
    recommendations = []

    retrieval_status = "unknown"
    retrieval_coverage_status = "unknown"
    answer_status = "unknown"
    missing_ids = list(missing_relevant_ids or [])

    # ----------------------------------------
    # RETRIEVAL QUALITY
    # ----------------------------------------

    has_missing_relevant = bool(missing_ids) or (
        required_relevant_count is not None
        and retrieved_relevant_count is not None
        and retrieved_relevant_count < required_relevant_count
    )

    if unanswerable is True and (required_relevant_count or 0) == 0:
        retrieval_status = "not_applicable"
        retrieval_coverage_status = "not_applicable"
    elif recall_at_k is not None:
        if recall_at_k < recall_threshold:
            retrieval_status = "poor"
            retrieval_coverage_status = (
                "retrieval_failure"
                if recall_at_k == 0.0
                else "partial_retrieval"
            )

            signals.append(
                "Retrieval recall is below the "
                "configured threshold."
            )

            recommendations.append(
                "Improve chunking, embedding quality, "
                "or retrieval configuration."
            )
        elif has_missing_relevant:
            retrieval_status = "partial"
            retrieval_coverage_status = "partial_retrieval"

            signals.append(
                "Some required relevant contexts are missing "
                "even though recall met the configured threshold."
            )

            recommendations.append(
                "Improve retrieval coverage to recover all "
                "required relevant contexts."
            )
        else:
            retrieval_status = "adequate"
            retrieval_coverage_status = "complete_retrieval"

    if (
        reciprocal_rank is not None
        and reciprocal_rank < 0.5
    ):
        signals.append(
            "The first relevant chunk appears "
            "low in the retrieval ranking."
        )

        recommendations.append(
            "Consider reranking retrieved chunks."
        )

    # ----------------------------------------
    # ANSWER QUALITY
    # ----------------------------------------

    if (
        abstention_status == "appropriate_full_abstention"
        and contradicted_claims == 0
        and unverifiable_claims == 0
    ):
        answer_status = "adequate"
        signals.append(
            "The answer appropriately abstained because "
            "the requested information was not in the evidence."
        )
    elif faithfulness_score is not None:
        if faithfulness_score < FAITHFULNESS_THRESHOLD:
            answer_status = "poor"

            signals.append(
                "The faithfulness judge found "
                "insufficiently supported claims."
            )

            recommendations.append(
                "Strengthen evidence-grounding "
                "instructions in the RAG prompt."
            )
        else:
            answer_status = "adequate"

    if (
        abstention_status != "appropriate_full_abstention"
        and semantic_similarity is not None
        and semantic_similarity
        < SEMANTIC_SIMILARITY_THRESHOLD
    ):
        faithfulness_passed = (
            faithfulness_score is not None
            and faithfulness_score >= FAITHFULNESS_THRESHOLD
            and contradicted_claims == 0
            and unverifiable_claims == 0
        )

        if faithfulness_passed:
            if answer_status == "adequate":
                answer_status = "review_recommended"

            signals.append(
                "Semantic similarity is below the configured "
                "threshold, but faithfulness checks passed. "
                "Possible reference wording mismatch; review recommended."
            )

            recommendations.append(
                "Review whether the generated answer is a valid "
                "paraphrase or concise equivalent of the reference."
            )
        elif faithfulness_score is None and semantic_similarity >= 0.5:
            if answer_status == "unknown":
                answer_status = "review_recommended"

            signals.append(
                "Semantic similarity is moderately below the "
                "threshold and faithfulness is unavailable; "
                "manual review recommended."
            )

            recommendations.append(
                "Review the generated answer against the "
                "benchmark reference."
            )
        else:
            answer_status = "poor"

            signals.append(
                "The generated answer has low semantic "
                "similarity to the reference answer."
            )

            recommendations.append(
                "Review the generated answer against "
                "the benchmark reference."
            )

    if contradicted_claims > 0:
        answer_status = "poor"

        signals.append(
            f"{contradicted_claims} claim(s) were "
            "classified as contradicted by evidence."
        )

        recommendations.append(
            "Inspect contradicted claims and "
            "their supporting passages."
        )

    if unverifiable_claims > 0:
        signals.append(
            f"{unverifiable_claims} claim(s) could "
            "not be verified from retrieved evidence."
        )

        recommendations.append(
            "Check whether the answer introduces "
            "information absent from the sources."
        )

    # ----------------------------------------
    # FAILURE CLASSIFICATION
    # ----------------------------------------

    if retrieval_status in ("poor", "partial"):
        failure_type = "retrieval_failure"

        explanation = (
            "The retrieval stage did not recover "
            "all of the labeled relevant evidence."
            if retrieval_status == "partial"
            else "The retrieval stage did not recover "
            "enough of the labeled relevant evidence."
        )

    elif (
        retrieval_status == "adequate"
        and answer_status == "poor"
    ):
        failure_type = "generation_failure"

        explanation = (
            "Relevant evidence was retrieved, "
            "but answer-quality checks identified "
            "a possible generation problem."
        )

    elif (
        retrieval_status in ("unknown", "not_applicable")
        and answer_status == "poor"
    ):
        failure_type = "answer_quality_issue"

        explanation = (
            "Answer-quality checks identified a "
            "possible problem, but retrieval "
            "ground truth is unavailable."
        )

    elif (
        retrieval_status in ("adequate", "not_applicable")
        and answer_status in ("adequate", "review_recommended")
    ):
        failure_type = "no_detected_failure"

        explanation = (
            "Grounding and retrieval checks passed, with a "
            "semantic similarity warning for review."
            if answer_status == "review_recommended"
            else "Retrieval and answer-quality metrics "
            "met the configured thresholds. "
            "This does not guarantee correctness."
        )

    else:
        failure_type = "insufficient_evidence"

        explanation = (
            "There is not enough evaluation "
            "evidence to classify this result."
        )

    # ----------------------------------------
    # ADDITIONAL WARNINGS
    # ----------------------------------------

    if recall_at_k is None:
        signals.append(
            "Retrieval relevance labels are missing "
            "or unavailable."
        )

    if semantic_similarity is None:
        signals.append(
            "Semantic similarity was not evaluated."
        )

    if faithfulness_score is None:
        signals.append(
            "Faithfulness was not evaluated."
        )

    # Remove repeated recommendations.
    recommendations = list(
        dict.fromkeys(recommendations)
    )

    return {
        "evaluator_version": "phase18_v1",
        "failure_type": failure_type,
        "retrieval_status": retrieval_status,
        "retrieval_coverage_status": retrieval_coverage_status,
        "retrieval_assessment": {
            "coverage_status": retrieval_coverage_status,
            "required_relevant_count": required_relevant_count,
            "retrieved_relevant_count": retrieved_relevant_count,
            "missing_relevant_ids": missing_ids,
            "recall_score": recall_at_k,
            "recall_threshold": recall_threshold,
            "threshold_passed": (
                recall_at_k >= recall_threshold
                if recall_at_k is not None
                else None
            ),
        },
        "answer_status": answer_status,
        "explanation": explanation,
        "signals": signals,
        "recommendations": recommendations,
        "thresholds": {
            "recall_at_k": recall_threshold,
            "semantic_similarity":
                SEMANTIC_SIMILARITY_THRESHOLD,
            "faithfulness": FAITHFULNESS_THRESHOLD,
        },
    }
