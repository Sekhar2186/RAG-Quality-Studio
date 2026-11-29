
import re
import time

from app.services.evaluation_service import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    exact_match,
    citation_validity,
    summarize_results,
)

from app.services.rag_service import (
    build_prompt,
    generate_with_ollama,
)

from app.services.semantic_evaluation_service import (
    semantic_similarity,
)

from app.services.faithfulness_service import (
    evaluate_faithfulness,
    FaithfulnessError,
)

from app.services.diagnosis_service import (
    diagnose_rag_failure,
)


def evaluate_live_question(
    example,
    project_id: int,
    k: int,
    vector_service,
    relevant_ids: list[str] | None = None,
    advanced_metrics: bool = False,
) -> dict:
    retrieved = vector_service.search(
        project_id=project_id,
        question=example.question,
        top_k=k,
    )

    if not retrieved:
        raise ValueError(
            "No indexed chunks were retrieved."
        )

    prompt = build_prompt(
        question=example.question,
        chunks=retrieved,
    )

    started = time.perf_counter()
    generated = generate_with_ollama(prompt)
    elapsed = time.perf_counter() - started

    answer = generated["answer"]

    retrieved_ids = [
        chunk["vector_id"]
        for chunk in retrieved
    ]

    cited_in_answer = re.findall(
        r"\[(chunk_\d+)\]",
        answer,
    )

    citation_ids = list(
        dict.fromkeys(cited_in_answer)
    )

    labels_available = relevant_ids is not None
    labels = relevant_ids or []

    metrics = {
        "precision_at_k": (
            precision_at_k(retrieved_ids, labels, k)
            if labels_available else None
        ),
        "recall_at_k": (
            recall_at_k(retrieved_ids, labels, k)
            if labels_available else None
        ),
        "reciprocal_rank": (
            reciprocal_rank(retrieved_ids, labels, k)
            if labels_available else None
        ),
        "exact_match": exact_match(
            answer,
            example.reference_answer,
        ),
        "citation_validity": citation_validity(
            citation_ids,
            retrieved_ids,
        ),
    }

    retrieved_contexts = [
        {
            "id": chunk["vector_id"],
            "text": chunk["text"],
            "document_id": chunk["document_id"],
            "chunk_id": chunk["chunk_id"],
            "chunk_index": chunk["chunk_index"],
            "similarity": chunk["similarity"],
        }
        for chunk in retrieved
    ]

    result = {
        "example_id": example.id,
        "question": example.question,
        "reference_answer": example.reference_answer,
        "generated_answer": answer,
        "retrieved_contexts": retrieved_contexts,
        "citation_ids": citation_ids,
        "relevant_context_ids": labels,
        "generation_time_seconds": round(elapsed, 3),
        "model": generated["model"],
        **metrics,
        "semantic_similarity": None,
        "faithfulness_score": None,
        "supported_claims": None,
        "contradicted_claims": None,
        "unverifiable_claims": None,
        "faithfulness_claims": None,
        "diagnosis": None,
    }

    if not advanced_metrics:
        return result

    # ----------------------------------------
    # SEMANTIC ANSWER SIMILARITY
    # ----------------------------------------

    similarity = semantic_similarity(
        generated_answer=answer,
        reference_answer=example.reference_answer,
    )

    # ----------------------------------------
    # FAITHFULNESS EVALUATION
    # ----------------------------------------

    faithfulness = evaluate_faithfulness(
        generated_answer=answer,
        retrieved_contexts=retrieved_contexts,
    )

    # ----------------------------------------
    # FAILURE DIAGNOSIS
    # ----------------------------------------

    diagnosis = diagnose_rag_failure(
        recall_at_k=metrics["recall_at_k"],
        reciprocal_rank=metrics["reciprocal_rank"],
        semantic_similarity=similarity,
        faithfulness_score=faithfulness[
            "faithfulness_score"
        ],
        contradicted_claims=faithfulness[
            "contradicted_claims"
        ],
        unverifiable_claims=faithfulness[
            "unverifiable_claims"
        ],
    )

    result.update(
        {
            "semantic_similarity": similarity,
            "faithfulness_score": faithfulness[
                "faithfulness_score"
            ],
            "supported_claims": faithfulness[
                "supported_claims"
            ],
            "contradicted_claims": faithfulness[
                "contradicted_claims"
            ],
            "unverifiable_claims": faithfulness[
                "unverifiable_claims"
            ],
            "faithfulness_claims": faithfulness[
                "claims"
            ],
            "diagnosis": diagnosis,
        }
    )

    return result


def summarize_live_results(results: list[dict]) -> dict:
    summary = summarize_results(results)

    similarity_values = [
        result["semantic_similarity"]
        for result in results
        if result.get("semantic_similarity") is not None
    ]

    faithfulness_values = [
        result["faithfulness_score"]
        for result in results
        if result.get("faithfulness_score") is not None
    ]

    summary["semantic_similarity"] = (
        round(
            sum(similarity_values) / len(similarity_values),
            4,
        )
        if similarity_values else None
    )

    summary["faithfulness_score"] = (
        round(
            sum(faithfulness_values) / len(faithfulness_values),
            4,
        )
        if faithfulness_values else None
    )

    summary["diagnosis_counts"] = {}

    for result in results:
        diagnosis = result.get("diagnosis")

        if diagnosis is None:
            continue

        failure_type = diagnosis["failure_type"]

        summary["diagnosis_counts"][failure_type] = (
            summary["diagnosis_counts"].get(
                failure_type, 0
            ) + 1
        )

    return summary
