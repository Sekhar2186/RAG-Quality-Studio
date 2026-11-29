from app.schemas.readiness import ReadinessPolicy


def normalize_question(question):

    if not isinstance(question, str):
        return None

    normalized = " ".join(
        question.casefold().split()
    )

    return normalized or None


def assess_evidence_sufficiency(
    results: list[dict],
    quality_gates: dict,
    policy: ReadinessPolicy,
):

    total = len(results)

    questions = {
        normalized
        for result in results
        if (
            normalized := normalize_question(
                result.get("question")
            )
        ) is not None
    }

    unique_count = len(questions)

    diagnosed_count = sum(
        isinstance(result.get("diagnosis"), dict)
        and isinstance(
            result["diagnosis"].get("findings"),
            list,
        )
        and isinstance(
            result["diagnosis"].get("failure_type"),
            str,
        )
        for result in results
    )

    diagnosis_coverage = (
        diagnosed_count / total
        if total
        else 0.0
    )

    blocking_reasons = []

    if total < policy.minimum_trace_count:

        blocking_reasons.append(
            "insufficient_trace_count"
        )

    if unique_count < policy.minimum_unique_questions:

        blocking_reasons.append(
            "insufficient_unique_questions"
        )

    if (
        diagnosis_coverage
        < policy.minimum_diagnosis_coverage
    ):

        blocking_reasons.append(
            "insufficient_diagnosis_coverage"
        )

    for metric in quality_gates[
        "insufficient_mandatory_metrics"
    ]:

        blocking_reasons.append(
            f"insufficient_metric_coverage:{metric}"
        )

    return {
        "method": "readiness_evidence_sufficiency",
        "evidence_sufficient": not blocking_reasons,
        "trace_count": total,
        "minimum_trace_count": (
            policy.minimum_trace_count
        ),
        "additional_traces_required": max(
            0,
            policy.minimum_trace_count - total,
        ),
        "unique_question_count": unique_count,
        "minimum_unique_questions": (
            policy.minimum_unique_questions
        ),
        "additional_unique_questions_required": max(
            0,
            policy.minimum_unique_questions - unique_count,
        ),
        "diagnosed_trace_count": diagnosed_count,
        "diagnosis_coverage": round(
            diagnosis_coverage,
            6,
        ),
        "minimum_diagnosis_coverage": (
            policy.minimum_diagnosis_coverage
        ),
        "blocking_reasons": blocking_reasons,
        "benchmark_representativeness_verified": False,
        "benchmark_independence_verified": False,
        "statistical_confidence_established": False,
        "limitations": [
            "Sample count alone does not establish representativeness.",
            "Unique questions are identified by normalized text.",
            "Paraphrased duplicates may remain undetected.",
            "Diagnosis availability does not establish diagnosis correctness.",
        ],
    }