from app.services.numerical_consistency_service import (
    extract_numerical_values,
)


def audit_numerical_consistency(
    answer: str,
    extracted_claims: list[str],
) -> dict:

    if not isinstance(answer, str):
        raise ValueError("Answer must be a string.")

    if not isinstance(extracted_claims, list):
        raise ValueError("Claims must be a list.")

    for claim in extracted_claims:
        if not isinstance(claim, str) or not claim.strip():
            raise ValueError("Invalid extracted claim.")

    original_values = set(
        extract_numerical_values(answer)
    )

    extracted_values = set()

    for claim in extracted_claims:
        extracted_values.update(
            extract_numerical_values(claim)
        )

    missing_values = original_values - extracted_values
    introduced_values = extracted_values - original_values

    result = {
        "status": "no_discrepancy_detected",
        "requires_review": False,
        "original_values": [
            str(v) for v in sorted(original_values)
        ],
        "extracted_values": [
            str(v) for v in sorted(extracted_values)
        ],
        "missing_values": [
            str(v) for v in sorted(missing_values)
        ],
        "introduced_values": [
            str(v) for v in sorted(introduced_values)
        ],
        "reason": (
            "Detected numerical values are preserved. "
            "Factual equivalence has not been established."
        ),
    }

    if not original_values and not extracted_values:
        result["status"] = "not_applicable"
        result["reason"] = (
            "No supported numerical values were detected."
        )

    elif missing_values or introduced_values:
        result["status"] = "numerical_discrepancy"
        result["requires_review"] = True
        result["reason"] = (
            "Numerical values differ between the answer "
            "and extracted claims. This may indicate "
            "an omission, modification, conversion, "
            "or equivalent numerical representation."
        )

    return result
