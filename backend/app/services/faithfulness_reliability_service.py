from math import isfinite


def assess_faithfulness_reliability(
    evaluated: dict,
    requested: bool,
) -> dict:

    score = evaluated.get("faithfulness_score")

    details = evaluated.get(
        "faithfulness_details"
    ) or {}

    audit = details.get(
        "numerical_audit"
    ) or {}

    integrity = details.get(
        "extraction_integrity"
    )

    errors = [
        error
        for error in evaluated.get(
            "evaluation_errors", []
        )
        if error.get("metric") == "faithfulness_score"
    ]

    def build_result(
        status,
        reason,
        usable=False,
    ):

        return {
            "status": status,
            "reason": reason,
            "raw_score": score,
            "usable_for_diagnosis": usable,
            "diagnostic_score": (
                score if usable else None
            ),
            "requires_review": status in (
                "requires_review",
                "evaluation_failed",
            ),
        }

    if not requested:

        return build_result(
            "not_evaluated",
            "Faithfulness evaluation was not requested.",
        )

    if errors:

        reasons = [
            error.get("reason", "")
            for error in errors
        ]

        missing_input_reasons = {
            "Generated answer is empty",
            "Retrieved evidence is unavailable",
        }

        if all(
            reason in missing_input_reasons
            for reason in reasons
        ):

            return build_result(
                "insufficient_evidence",
                "; ".join(reasons),
            )

        return build_result(
            "evaluation_failed",
            "; ".join(reasons),
        )

    if (
        details.get("question_aware") is True
        or details.get("method")
        == "contextual_faithfulness_v2"
        or integrity is not None
    ):

        if not isinstance(integrity, dict):

            return build_result(
                "requires_review",
                "Contextual extraction integrity is unavailable.",
            )

        if (
            integrity.get("method")
            != "contextual_extraction_integrity_v2"
        ):

            return build_result(
                "requires_review",
                "Contextual integrity method is unverified.",
            )

        if (
            integrity.get("requires_review") is True
            or details.get("requires_review") is True
        ):

            return build_result(
                "requires_review",
                "Contextual extraction integrity requires review.",
            )

        if (
            integrity.get("requires_review") is not False
            or integrity.get("status")
            != "no_blocking_warning"
        ):

            return build_result(
                "requires_review",
                "Contextual integrity assessment is incomplete.",
            )

        if (
            integrity.get("numerical_audit")
            != audit
        ):

            return build_result(
                "requires_review",
                "Numerical audit records are inconsistent.",
            )

        total = details.get("total_claims")

        claims = details.get("claims")

        if (
            not isinstance(total, int)
            or isinstance(total, bool)
            or total < 0
            or not isinstance(claims, list)
            or len(claims) != total
            or integrity.get("claim_count") != total
        ):

            return build_result(
                "requires_review",
                "Contextual claim counts are inconsistent.",
            )

        if any(
            not isinstance(claim, dict)
            or claim.get("verdict") not in (
                "supported",
                "contradicted",
                "not_enough_information",
            )
            for claim in claims
        ):

            return build_result(
                "requires_review",
                "Invalid contextual claim verdicts.",
            )

        supported = sum(
            claim["verdict"] == "supported"
            for claim in claims
        )

        contradicted = sum(
            claim["verdict"] == "contradicted"
            for claim in claims
        )

        unverifiable = sum(
            claim["verdict"] == "not_enough_information"
            for claim in claims
        )

        if (
            details.get("supported_claims") != supported
            or details.get("contradicted_claims") != contradicted
            or details.get("unverifiable_claims") != unverifiable
        ):

            return build_result(
                "requires_review",
                "Contextual verdict counts are inconsistent.",
            )

        expected_score = (
            round(supported / total, 4)
            if total
            else None
        )

        if (
            score != expected_score
            or details.get("faithfulness_score")
            != expected_score
        ):

            return build_result(
                "requires_review",
                "Contextual faithfulness scores are inconsistent.",
            )

    if audit.get("requires_review") is True:

        return build_result(
            "requires_review",
            "Numerical extraction integrity requires review.",
        )

    if score is None:

        if details.get("total_claims") == 0:

            return build_result(
                "not_applicable",
                "No factual claims were identified for scoring.",
            )

        return build_result(
            "insufficient_evidence",
            "No faithfulness score is available.",
        )

    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not isfinite(score)
        or not 0 <= score <= 1
    ):

        return build_result(
            "requires_review",
            "The calculated faithfulness score is invalid.",
        )

    if not details:

        return build_result(
            "requires_review",
            "Claim-level evaluation details are unavailable.",
        )

    if (
        audit.get("status") not in (
            "no_discrepancy_detected",
            "not_applicable",
        )
        or audit.get("requires_review") is not False
    ):

        return build_result(
            "requires_review",
            "Numerical integrity assessment is unavailable or incomplete.",
        )

    if (
        not isinstance(details.get("total_claims"), int)
        or isinstance(details.get("total_claims"), bool)
        or details["total_claims"] <= 0
    ):

        return build_result(
            "requires_review",
            "Claim count is missing or inconsistent.",
        )

    return build_result(
        "provisional",
        (
            "No numerical integrity warning was detected. "
            "Extraction completeness and judge accuracy "
            "are not guaranteed."
        ),
        usable=True,
    )