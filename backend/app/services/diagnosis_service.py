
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
    answer_status = "unknown"

    # ----------------------------------------
    # RETRIEVAL QUALITY
    # ----------------------------------------

    if recall_at_k is not None:
        if recall_at_k < RETRIEVAL_RECALL_THRESHOLD:
            retrieval_status = "poor"

            signals.append(
                "Retrieval recall is below the "
                "configured threshold."
            )

            recommendations.append(
                "Improve chunking, embedding quality, "
                "or retrieval configuration."
            )
        else:
            retrieval_status = "adequate"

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

    if faithfulness_score is not None:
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
        semantic_similarity is not None
        and semantic_similarity
        < SEMANTIC_SIMILARITY_THRESHOLD
    ):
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

    if retrieval_status == "poor":
        failure_type = "retrieval_failure"

        explanation = (
            "The retrieval stage did not recover "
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
        retrieval_status == "unknown"
        and answer_status == "poor"
    ):
        failure_type = "answer_quality_issue"

        explanation = (
            "Answer-quality checks identified a "
            "possible problem, but retrieval "
            "ground truth is unavailable."
        )

    elif (
        retrieval_status == "adequate"
        and answer_status == "adequate"
    ):
        failure_type = "no_detected_failure"

        explanation = (
            "Retrieval and answer-quality metrics "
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
        "failure_type": failure_type,
        "retrieval_status": retrieval_status,
        "answer_status": answer_status,
        "explanation": explanation,
        "signals": signals,
        "recommendations": recommendations,
        "thresholds": {
            "recall_at_k": RETRIEVAL_RECALL_THRESHOLD,
            "semantic_similarity":
                SEMANTIC_SIMILARITY_THRESHOLD,
            "faithfulness": FAITHFULNESS_THRESHOLD,
        },
    }
