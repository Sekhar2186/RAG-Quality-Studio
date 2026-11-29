
import re
import string
from statistics import mean


def normalize_answer(text: str) -> str:
    text = text.lower()
    text = text.translate(
        str.maketrans("", "", string.punctuation)
    )
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())


def precision_at_k(
    retrieved_ids: list[str],
    relevant_ids: list[str],
    k: int,
) -> float | None:
    if k < 1:
        raise ValueError("k must be at least 1")

    if not relevant_ids:
        return None

    relevant = set(relevant_ids)
    hits = sum(
        1 for item in retrieved_ids[:k]
        if item in relevant
    )

    return hits / k


def recall_at_k(
    retrieved_ids: list[str],
    relevant_ids: list[str],
    k: int,
) -> float | None:
    if k < 1:
        raise ValueError("k must be at least 1")

    relevant = set(relevant_ids)

    if not relevant:
        return None

    retrieved = set(retrieved_ids[:k])
    hits = len(retrieved & relevant)

    return hits / len(relevant)


def reciprocal_rank(
    retrieved_ids: list[str],
    relevant_ids: list[str],
    k: int,
) -> float | None:
    if k < 1:
        raise ValueError("k must be at least 1")

    relevant = set(relevant_ids)

    if not relevant:
        return None

    for rank, item in enumerate(
        retrieved_ids[:k],
        start=1,
    ):
        if item in relevant:
            return 1.0 / rank

    return 0.0


def exact_match(
    generated_answer: str,
    reference_answer: str,
) -> float:
    return float(
        normalize_answer(generated_answer)
        == normalize_answer(reference_answer)
    )


def citation_validity(
    citation_ids: list[str],
    retrieved_ids: list[str],
) -> float | None:
    if not citation_ids:
        return None

    retrieved = set(retrieved_ids)

    valid = sum(
        1 for citation in citation_ids
        if citation in retrieved
    )

    return valid / len(citation_ids)


def evaluate_example(
    example,
    k: int = 3,
) -> dict:
    retrieved_ids = [
        context["id"]
        for context in example.retrieved_contexts
    ]

    relevant_ids = example.relevant_context_ids

    return {
        "precision_at_k": precision_at_k(
            retrieved_ids, relevant_ids, k
        ),
        "recall_at_k": recall_at_k(
            retrieved_ids, relevant_ids, k
        ),
        "reciprocal_rank": reciprocal_rank(
            retrieved_ids, relevant_ids, k
        ),
        "exact_match": exact_match(
            example.generated_answer,
            example.reference_answer,
        ),
        "citation_validity": citation_validity(
            example.citation_ids,
            retrieved_ids,
        ),
    }


def summarize_results(results: list[dict]) -> dict:
    metric_names = (
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "exact_match",
        "citation_validity",
    )

    summary = {}

    for metric in metric_names:
        values = [
            result[metric]
            for result in results
            if result[metric] is not None
        ]

        summary[metric] = (
            round(mean(values), 4)
            if values else None
        )

    return summary
