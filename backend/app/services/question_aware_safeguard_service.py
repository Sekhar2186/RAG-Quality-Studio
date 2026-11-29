import re

from app.services.numerical_audit_service import (
    audit_numerical_consistency,
)


ABSTENTION_RESPONSES = {
    "i don't know",
    "i do not know",
    "i am not sure",
    "i'm not sure",
    "insufficient information",
    "not enough information",
    "i cannot find the information",
    "i cannot answer this question",
    "unknown",
}


def normalize_text(text: str) -> str:

    return " ".join(
        text.casefold().split()
    ).rstrip(".!?").strip()


def tokenize(text: str) -> set[str]:

    return set(
        re.findall(
            r"\b[\w]+\b",
            text.casefold(),
        )
    )


def assess_question_aware_extraction(
    question: str,
    answer: str,
    claims: list[str],
) -> dict:

    if not isinstance(question, str):
        raise ValueError("Question must be a string.")

    if not isinstance(answer, str):
        raise ValueError("Answer must be a string.")

    if not isinstance(claims, list):
        raise ValueError("Claims must be a list.")

    if any(
        not isinstance(claim, str) or not claim.strip()
        for claim in claims
    ):
        raise ValueError("Invalid extracted claim.")

    reasons = []

    normalized_answer = normalize_text(answer)

    answer_words = re.findall(
        r"\b[\w]+\b",
        answer,
    )

    short_answer = (
        0 < len(answer_words) <= 5
    )

    known_abstention = (
        normalized_answer in ABSTENTION_RESPONSES
    )

    if not answer.strip() and claims:
        reasons.append(
            "Claims were extracted from an empty answer."
        )

    if known_abstention and claims:
        reasons.append(
            "Factual claims were extracted from a recognized abstention."
        )

    if short_answer and len(claims) > 1:
        reasons.append(
            "A short answer expanded into multiple claims."
        )

    if (
        answer.strip()
        and not known_abstention
        and not claims
    ):
        reasons.append(
            "A nonempty answer produced no claims."
        )

    source_tokens = (
        tokenize(question) | tokenize(answer)
    )

    extracted_tokens = set()

    for claim in claims:
        extracted_tokens.update(
            tokenize(claim)
        )

    introduced_tokens = sorted(
        extracted_tokens - source_tokens
    )

    numerical_audit = audit_numerical_consistency(
        answer,
        claims,
    )

    if numerical_audit["requires_review"]:
        reasons.append(
            "Numerical extraction discrepancy detected."
        )

    return {
        "method": "question_aware_extraction_safeguard",
        "status": (
            "requires_review"
            if reasons
            else "no_warning_detected"
        ),
        "requires_review": bool(reasons),
        "reasons": reasons,
        "short_answer": short_answer,
        "known_abstention": known_abstention,
        "claim_count": len(claims),
        "introduced_tokens": introduced_tokens,
        "numerical_audit": numerical_audit,
        "limitations": [
            "Short-answer expansion is a heuristic.",
            "Some short answers contain multiple valid assertions.",
            "Introduced tokens do not necessarily indicate invented facts.",
            "Numerical values supplied by a question may trigger review.",
            "Passing these checks does not establish factual equivalence.",
        ],
    }