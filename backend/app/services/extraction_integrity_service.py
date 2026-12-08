import re

from app.services.numerical_audit_service import (
    audit_numerical_consistency,
)

from app.services.extraction_safeguard_service import (
    KNOWN_CONVERSATIONAL_RESPONSES,
)

from app.services.question_aware_safeguard_service import (
    ABSTENTION_RESPONSES,
)

from app.services.abstention_service import (
    is_full_abstention_answer,
)


def normalize_text(text: str) -> str:
    return " ".join(
        text.casefold().split()
    ).rstrip(".!?").strip()


def tokenize(text: str) -> set[str]:
    return set(
        re.findall(r"\b\w+\b", text.casefold())
    )


def resolve_simple_confirmation(
    question: str,
    answer: str,
):
    normalized_answer = normalize_text(answer)

    if normalized_answer != "yes":
        return None

    match = re.fullmatch(
        r"Is (the [^?]+?) (\d+(?:\.\d+)?(?:\s+[a-zA-Z]+)?)\?",
        question.strip(),
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    subject, value = match.groups()

    if re.search(
        r"\b(not|and|or|if|unless|than|least|most)\b",
        subject,
        flags=re.IGNORECASE,
    ):
        return None

    return f"{subject} is {value}"


def assess_extraction_integrity(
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
    warnings = []

    normalized_answer = normalize_text(answer)

    nonfactual_responses = (
        ABSTENTION_RESPONSES
        | KNOWN_CONVERSATIONAL_RESPONSES
    )

    recognized_nonfactual = (
        normalized_answer in nonfactual_responses
        or is_full_abstention_answer(answer)
    )

    if not answer.strip() and claims:
        reasons.append(
            "Claims extracted from an empty answer."
        )

    if recognized_nonfactual and claims:
        reasons.append(
            "Claims extracted from a recognized "
            "nonfactual response."
        )

    if (
        answer.strip()
        and not recognized_nonfactual
        and not claims
    ):
        reasons.append(
            "A nonempty answer produced no claims."
        )

    confirmation = resolve_simple_confirmation(
        question,
        answer,
    )

    inheritance_used = False
    numerical_source = answer

    if (
        confirmation is not None
        and len(claims) == 1
        and normalize_text(claims[0])
        == normalize_text(confirmation)
    ):
        numerical_source = confirmation
        inheritance_used = True

    numerical_audit = audit_numerical_consistency(
        numerical_source,
        claims,
    )

    if numerical_audit["requires_review"]:
        reasons.append(
            "Numerical extraction discrepancy detected."
        )

    answer_word_count = len(
        re.findall(r"\b\w+\b", answer)
    )

    short_answer = (
        0 < answer_word_count <= 5
    )

    contains_multiple_values = bool(
        re.search(
            r"\b(and|or)\b|,|;",
            answer,
            flags=re.IGNORECASE,
        )
    )

    if short_answer and len(claims) > 1:

        if not contains_multiple_values:
            reasons.append(
                "Unexpected expansion of a short answer."
            )

        else:
            warnings.append(
                "Short answer contains multiple values. "
                "Atomic separation requires inspection."
            )

    source_tokens = (
        tokenize(question) | tokenize(answer)
    )

    claim_tokens = set()

    for claim in claims:
        claim_tokens.update(tokenize(claim))

    introduced_tokens = sorted(
        claim_tokens - source_tokens
    )

    if introduced_tokens:
        warnings.append(
            "New words were introduced during "
            "contextualization."
        )

    return {
        "method": "contextual_extraction_integrity_v2",
        "status": (
            "requires_review"
            if reasons
            else "no_blocking_warning"
        ),
        "requires_review": bool(reasons),
        "reasons": reasons,
        "warnings": warnings,
        "claim_count": len(claims),
        "short_answer": short_answer,
        "recognized_nonfactual": recognized_nonfactual,
        "numerical_inheritance_used": inheritance_used,
        "introduced_tokens": introduced_tokens,
        "numerical_audit": numerical_audit,
        "limitations": [
            "Numerical inheritance is restricted "
            "to simple affirmative confirmations.",
            "Lexical checks cannot establish "
            "semantic equivalence.",
            "Multiple-value detection is heuristic.",
            "Extraction completeness is not guaranteed.",
        ],
    }