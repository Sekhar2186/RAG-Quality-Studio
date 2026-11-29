
import re


def normalize_claim_identity(claim: str) -> str:
    """
    Normalize harmless formatting differences while
    preserving factual content.
    """
    normalized = re.sub(r"\s+", " ", claim).strip()

    if normalized.endswith("."):
        normalized = normalized[:-1].rstrip()

    return normalized


def claims_have_same_identity(
    original_claim: str,
    returned_claim: str,
) -> bool:
    """
    Check whether two claims differ only in
    permitted formatting.
    """
    original = normalize_claim_identity(original_claim)
    returned = normalize_claim_identity(returned_claim)

    if not original or not returned:
        return False

    return original == returned
