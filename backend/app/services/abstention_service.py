import re
from typing import Any

from app.services.question_aware_safeguard_service import (
    ABSTENTION_RESPONSES,
)


ABSTENTION_PATTERNS = [
    re.compile(
        r"\bnot\s+(?:specified|mentioned|stated|provided|available|found|included|given)\s+in\s+(?:the\s+)?(?:provided\s+)?(?:evidence|context|sources?|documents?|policy|policies|text|information)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:provided\s+)?(?:evidence|context|sources?|documents?|policy|policies|text)\s+(?:do|does)\s+not\s+(?:specify|mention|state|contain|provide|include|indicate)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bno\s+(?:information|evidence|details?|mention)\s+(?:is\s+)?(?:provided|available|found|specified|given)\s+(?:in\s+(?:the\s+)?(?:evidence|context|sources?|documents?|policy))?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\binsufficient\s+(?:evidence|information|context)\s+(?:provided\s+)?to\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bcannot\s+(?:determine|verify|answer|confirm)\s+(?:this\s+)?from\s+(?:the\s+)?(?:provided\s+)?(?:evidence|context|sources?|documents?)\b",
        re.IGNORECASE,
    ),
]

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "that", "this", "these", "those",
    "it", "its", "as", "if", "not", "no", "can", "into", "than", "then",
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "minimum", "maximum", "requirement", "required",
}


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split()).rstrip(".!?").strip()


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"\b[a-z0-9]{3,}\b", text.casefold())
        if tok not in STOPWORDS
    }


def split_answer_sentences(answer: str) -> list[str]:
    parts = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", answer.strip())
        if s.strip()
    ]
    return parts if parts else ([answer.strip()] if answer.strip() else [])


def is_abstention_sentence(sentence: str) -> bool:
    if not sentence or not sentence.strip():
        return False
    if _normalize(sentence) in ABSTENTION_RESPONSES:
        return True
    return any(pattern.search(sentence) for pattern in ABSTENTION_PATTERNS)


def is_full_abstention_answer(answer: str) -> bool:
    sentences = split_answer_sentences(answer)
    if not sentences:
        return False
    return all(is_abstention_sentence(s) for s in sentences)


def assess_abstention(
    question: str,
    answer: str,
    retrieved_contexts: list[dict] | None = None,
    relevant_context_ids: list[str] | None = None,
) -> dict[str, Any]:
    """
    Separate explicit abstention / missing-evidence statements
    from substantive factual assertions and evaluate whether
    abstention is appropriate given the retrieved evidence.
    """
    sentences = split_answer_sentences(answer or "")
    abstention_sentences = [s for s in sentences if is_abstention_sentence(s)]
    substantive_sentences = [s for s in sentences if not is_abstention_sentence(s)]

    contexts = retrieved_contexts or []
    context_text = " ".join(
        str(c.get("text", "")) for c in contexts if isinstance(c, dict)
    )
    context_tokens = _content_tokens(context_text)
    question_tokens = _content_tokens(question or "")

    # Heuristic check: does retrieved context appear to cover the question?
    if question_tokens and context_tokens:
        question_coverage = len(question_tokens & context_tokens) / len(question_tokens)
    else:
        question_coverage = 0.0

    retrieved_ids = {
        str(c.get("id", c.get("vector_id", "")))
        for c in contexts
        if isinstance(c, dict)
    }
    has_missing_relevant = bool(
        relevant_context_ids
        and (set(relevant_context_ids) - retrieved_ids)
    )
    has_retrieved_relevant = bool(
        relevant_context_ids
        and (set(relevant_context_ids) & retrieved_ids)
    )

    if not sentences:
        classification = "empty_answer"
    elif abstention_sentences and not substantive_sentences:
        # Full abstention: check whether evidence actually appears available
        if (
            not has_missing_relevant
            and (has_retrieved_relevant or question_coverage >= 0.55)
            and context_text.strip()
        ):
            classification = "inappropriate_full_abstention"
        else:
            classification = "appropriate_full_abstention"
    elif abstention_sentences and substantive_sentences:
        classification = "appropriate_partial_abstention"
    elif has_missing_relevant and not abstention_sentences:
        classification = "no_abstention"
    else:
        classification = "substantive_response"

    return {
        "classification": classification,
        "has_abstention": bool(abstention_sentences),
        "is_full_abstention": bool(abstention_sentences and not substantive_sentences),
        "is_partial_abstention": bool(abstention_sentences and substantive_sentences),
        "abstention_sentences": abstention_sentences,
        "substantive_sentences": substantive_sentences,
        "substantive_text": " ".join(substantive_sentences),
        "evidence_potentially_available": bool(
            not has_missing_relevant
            and (has_retrieved_relevant or question_coverage >= 0.55)
            and context_text.strip()
        ),
    }
