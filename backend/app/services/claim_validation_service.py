
from app.services.ollama_judge_service import FaithfulnessError


VALID_VERDICTS = {
    "supported",
    "contradicted",
    "not_enough_information",
}


def validate_claims(judge_result: dict) -> list[dict]:
    claims = judge_result.get("claims")

    if not isinstance(claims, list):
        raise FaithfulnessError(
            "Judge response must contain a claims list."
        )

    if len(claims) > 10:
        raise FaithfulnessError(
            "Judge returned more than 10 claims."
        )

    validated = []

    for item in claims:
        if not isinstance(item, dict):
            raise FaithfulnessError(
                "Each claim must be an object."
            )

        claim = item.get("claim")
        verdict = item.get("verdict")
        reason = item.get("reason")

        if not isinstance(claim, str) or not claim.strip():
            raise FaithfulnessError(
                "Each claim needs nonempty text."
            )

        if not isinstance(verdict, str) or verdict not in VALID_VERDICTS:
            raise FaithfulnessError(
                f"Invalid claim verdict: {verdict}"
            )

        if not isinstance(reason, str) or not reason.strip():
            raise FaithfulnessError(
                "Each claim needs an explanation."
            )

        validated.append(
            {
                "claim": claim.strip(),
                "verdict": verdict,
                "reason": reason.strip(),
            }
        )

    return validated
