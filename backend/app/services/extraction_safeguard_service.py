import re

KNOWN_CONVERSATIONAL_RESPONSES = {
    "hello",
    "hi",
    "hey",
    "good morning",
    "good afternoon",
    "good evening",
    "thank you",
    "thanks",
    "thank you for your question",
    "you're welcome",
    "you are welcome",
    "could you please clarify your question",
    "could you clarify your question",
    "please clarify your question",
    "can you provide more details",
    "please provide more details",
    "i cannot find the information",
}


def normalize_conversational_text(text: str) -> str:
    normalized = re.sub(
        r"\s+",
        " ",
        text.casefold(),
    ).strip()

    return normalized.rstrip(".!?").strip()


def assess_empty_extraction(
    answer: str,
    extracted_claims: list[str],
) -> dict:
    """
    Detect potentially unsafe empty claim extractions.

    This is a conservative safeguard, not a general
    factual claim classifier.
    """

    if not isinstance(answer, str):
        raise ValueError("Answer must be a string.")

    if not isinstance(extracted_claims, list):
        raise ValueError("Extracted claims must be a list.")

    for claim in extracted_claims:
        if not isinstance(claim, str) or not claim.strip():
            raise ValueError("Invalid extracted claim.")

    if extracted_claims:
        return {
            "status": "claims_present",
            "requires_review": False,
            "reason": (
                "Claims are present. Extraction "
                "completeness has not been established."
            ),
        }

    if not answer.strip():
        return {
            "status": "empty_answer",
            "requires_review": False,
            "reason": "The answer contains no text.",
        }

    normalized = normalize_conversational_text(answer)

    if normalized in KNOWN_CONVERSATIONAL_RESPONSES:
        return {
            "status": "no_factual_claims_expected",
            "requires_review": False,
            "reason": (
                "The answer matches a recognized "
                "conversational response."
            ),
        }

    return {
        "status": "extraction_uncertain",
        "requires_review": True,
        "reason": (
            "A nonempty answer produced no factual "
            "claims. Extraction completeness cannot "
            "be established."
        ),
    }
