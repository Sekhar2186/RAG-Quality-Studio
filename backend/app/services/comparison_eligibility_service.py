
from math import isfinite
from typing import Any

from app.services.trace_matching_service import (
    get_field,
    normalize_question,
    get_benchmark_id,
)


METRIC_NAMES = (
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "exact_match",
    "citation_validity",
    "semantic_similarity",
    "faithfulness_score",
    "generation_time_seconds",
)


def is_non_blank_text(value: Any) -> bool:

    return (
        isinstance(value, str)
        and bool(value.strip())
    )


def is_valid_id_list(
    value: Any,
    require_nonempty: bool = True,
) -> bool:

    if not isinstance(value, list):
        return False

    if require_nonempty and not value:
        return False

    return all(
        is_non_blank_text(item)
        for item in value
    )


def has_retrieved_contexts(trace: Any) -> bool:

    contexts = get_field(
        trace,
        "retrieved_contexts",
    )

    if not isinstance(contexts, list):
        return False

    ids = []

    for context in contexts:

        context_id = get_field(context, "id")

        text = get_field(context, "text")

        if not is_non_blank_text(context_id):
            return False

        if not is_non_blank_text(text):
            return False

        ids.append(context_id)

    return len(ids) == len(set(ids))


def has_nonempty_evidence(trace: Any) -> bool:

    contexts = get_field(
        trace,
        "retrieved_contexts",
    )

    return (
        has_retrieved_contexts(trace)
        and bool(contexts)
    )


def is_valid_latency(value: Any) -> bool:

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    try:

        return isfinite(value) and value >= 0

    except OverflowError:

        return False


def assess_reference_compatibility(
    baseline: Any,
    optimized: Any,
) -> dict:

    before = get_field(
        baseline,
        "reference_answer",
    )

    after = get_field(
        optimized,
        "reference_answer",
    )

    if (
        not is_non_blank_text(before)
        or not is_non_blank_text(after)
    ):

        return {
            "status": "missing_reference",
            "compatible": False,
            "reason": (
                "A nonempty reference answer is "
                "required on both sides."
            ),
        }

    if before != after:

        return {
            "status": "changed_reference",
            "compatible": False,
            "reason": (
                "Reference answers differ "
                "between the two traces."
            ),
        }

    return {
        "status": "compatible",
        "compatible": True,
        "reason": "Reference answers are identical.",
    }


def assess_relevance_compatibility(
    baseline: Any,
    optimized: Any,
) -> dict:

    before = get_field(
        baseline,
        "relevant_context_ids",
    )

    after = get_field(
        optimized,
        "relevant_context_ids",
    )

    if (
        not is_valid_id_list(before)
        or not is_valid_id_list(after)
    ):

        return {
            "status": "missing_relevance_labels",
            "compatible": False,
            "reason": (
                "Valid nonempty relevance labels "
                "are required on both sides."
            ),
            "removed_relevant_ids": [],
            "added_relevant_ids": [],
        }

    before_ids = set(before)

    after_ids = set(after)

    removed = sorted(
        before_ids - after_ids
    )

    added = sorted(
        after_ids - before_ids
    )

    if before_ids != after_ids:

        return {
            "status": "changed_relevance_labels",
            "compatible": False,
            "reason": (
                "Relevant context ID sets differ."
            ),
            "removed_relevant_ids": removed,
            "added_relevant_ids": added,
        }

    return {
        "status": "compatible",
        "compatible": True,
        "reason": (
            "Relevant context ID sets are identical."
        ),
        "removed_relevant_ids": [],
        "added_relevant_ids": [],
    }


def assess_context_consistency(
    baseline: Any,
    optimized: Any,
) -> dict:

    if (
        not has_retrieved_contexts(baseline)
        or not has_retrieved_contexts(optimized)
    ):

        return {
            "status": "unverified",
            "shared_context_count": None,
            "changed_context_ids": [],
        }

    before = {
        get_field(context, "id"):
        get_field(context, "text")

        for context in get_field(
            baseline,
            "retrieved_contexts",
        )
    }

    after = {
        get_field(context, "id"):
        get_field(context, "text")

        for context in get_field(
            optimized,
            "retrieved_contexts",
        )
    }

    shared_ids = set(before) & set(after)

    changed_ids = sorted(
        context_id
        for context_id in shared_ids
        if before[context_id] != after[context_id]
    )

    if changed_ids:

        status = "changed_context_content"

    elif shared_ids:

        status = "shared_contexts_consistent"

    else:

        status = "no_shared_contexts"

    return {
        "status": status,
        "shared_context_count": len(shared_ids),
        "changed_context_ids": changed_ids,
    }


def create_metric_eligibility(
    reasons: list[str],
) -> dict:

    return {
        "eligible": not reasons,
        "status": (
            "input_eligible"
            if not reasons
            else "input_ineligible"
        ),
        "reasons": list(reasons),
    }


def assess_pair_eligibility(
    baseline: Any,
    optimized: Any,
) -> dict:

    baseline_id = get_field(baseline, "id")

    optimized_id = get_field(optimized, "id")

    baseline_question = normalize_question(
        get_field(baseline, "question")
    )

    optimized_question = normalize_question(
        get_field(optimized, "question")
    )

    if baseline_question != optimized_question:

        raise ValueError(
            "Comparison requires matching questions"
        )

    if (
        get_benchmark_id(baseline)
        != get_benchmark_id(optimized)
    ):

        raise ValueError(
            "Comparison requires matching benchmark IDs"
        )

    reference = assess_reference_compatibility(
        baseline,
        optimized,
    )

    relevance = assess_relevance_compatibility(
        baseline,
        optimized,
    )

    context_consistency = (
        assess_context_consistency(
            baseline,
            optimized,
        )
    )

    retrieval_reasons = []

    reference_reasons = []

    semantic_reasons = []

    citation_reasons = []

    faithfulness_reasons = []

    latency_reasons = []

    both_context_lists_available = (
        has_retrieved_contexts(baseline)
        and has_retrieved_contexts(optimized)
    )

    both_answers_available = (
        isinstance(
            get_field(baseline, "generated_answer"),
            str,
        )
        and isinstance(
            get_field(optimized, "generated_answer"),
            str,
        )
    )

    both_answers_nonempty = (
        is_non_blank_text(
            get_field(baseline, "generated_answer")
        )
        and is_non_blank_text(
            get_field(optimized, "generated_answer")
        )
    )

    if not relevance["compatible"]:

        retrieval_reasons.append(
            relevance["status"]
        )

    if not both_context_lists_available:

        retrieval_reasons.append(
            "retrieved_contexts_unavailable"
        )

        citation_reasons.append(
            "retrieved_contexts_unavailable"
        )

    if not reference["compatible"]:

        reference_reasons.append(
            reference["status"]
        )

    if not both_answers_available:

        reference_reasons.append(
            "generated_answer_unavailable"
        )

    semantic_reasons.extend(
        reference_reasons
    )

    if not both_answers_nonempty:

        semantic_reasons.append(
            "nonempty_generated_answers_required"
        )

        faithfulness_reasons.append(
            "nonempty_generated_answers_required"
        )

    if not (
        is_valid_id_list(
            get_field(baseline, "citation_ids")
        )
        and is_valid_id_list(
            get_field(optimized, "citation_ids")
        )
    ):

        citation_reasons.append(
            "citation_ids_unavailable"
        )

    if not (
        has_nonempty_evidence(baseline)
        and has_nonempty_evidence(optimized)
    ):

        faithfulness_reasons.append(
            "nonempty_retrieved_evidence_required"
        )

    if not (
        is_valid_latency(
            get_field(
                baseline,
                "generation_time_seconds",
            )
        )
        and is_valid_latency(
            get_field(
                optimized,
                "generation_time_seconds",
            )
        )
    ):

        latency_reasons.append(
            "valid_generation_timings_required"
        )

    warnings = []

    if reference["status"] == "changed_reference":

        warnings.append(
            "Reference answers changed between versions."
        )

    if relevance["status"] == "changed_relevance_labels":

        warnings.append(
            "Relevance labels changed between versions."
        )

    if (
        context_consistency["status"]
        == "changed_context_content"
    ):

        retrieval_reasons.append(
            "shared_context_content_changed"
        )

        warnings.append(
            "Identical context IDs contain different "
            "text across versions."
        )

    metric_eligibility = {
        "precision_at_k":
            create_metric_eligibility(
                retrieval_reasons
            ),

        "recall_at_k":
            create_metric_eligibility(
                retrieval_reasons
            ),

        "reciprocal_rank":
            create_metric_eligibility(
                retrieval_reasons
            ),

        "exact_match":
            create_metric_eligibility(
                reference_reasons
            ),

        "semantic_similarity":
            create_metric_eligibility(
                semantic_reasons
            ),

        "citation_validity":
            create_metric_eligibility(
                citation_reasons
            ),

        "faithfulness_score":
            create_metric_eligibility(
                faithfulness_reasons
            ),

        "generation_time_seconds":
            create_metric_eligibility(
                latency_reasons
            ),
    }

    eligible_metrics = [
        metric
        for metric in METRIC_NAMES
        if metric_eligibility[metric]["eligible"]
    ]

    ineligible_metrics = [
        metric
        for metric in METRIC_NAMES
        if not metric_eligibility[metric]["eligible"]
    ]

    if not eligible_metrics:

        status = "no_eligible_metrics"

    elif not ineligible_metrics:

        status = "all_metric_inputs_eligible"

    else:

        status = "partially_eligible"

    return {
        "method": "benchmark_input_eligibility",
        "baseline_trace_id": baseline_id,
        "optimized_trace_id": optimized_id,
        "question": get_field(baseline, "question"),
        "status": status,
        "reference_compatibility": reference,
        "relevance_compatibility": relevance,
        "context_consistency": context_consistency,
        "eligible_metric_count": len(
            eligible_metrics
        ),
        "ineligible_metric_count": len(
            ineligible_metrics
        ),
        "eligible_metrics": eligible_metrics,
        "ineligible_metrics": ineligible_metrics,
        "metric_eligibility": metric_eligibility,
        "warnings": warnings,
        "limitations": [
            (
                "Input eligibility does not guarantee "
                "valid or comparable evaluation scores."
            ),
            (
                "Evaluation configuration compatibility "
                "requires separate verification."
            ),
            (
                "Identical relevance IDs do not prove "
                "that the complete document corpus "
                "is unchanged."
            ),
            (
                "Faithfulness scores require separate "
                "evaluator reliability checks."
            ),
            (
                "Latency comparison requires comparable "
                "measurement conditions."
            ),
        ],
    }


def summarize_comparison_eligibility(
    assessments: list[dict],
) -> dict:

    total_count = len(assessments)

    metric_summary = {}

    for metric in METRIC_NAMES:

        eligible_count = sum(
            assessment["metric_eligibility"][
                metric
            ]["eligible"]

            for assessment in assessments
        )

        metric_summary[metric] = {
            "eligible_count": eligible_count,
            "ineligible_count": (
                total_count - eligible_count
            ),
            "total_count": total_count,
            "eligibility_rate": (
                round(
                    eligible_count / total_count,
                    4,
                )
                if total_count
                else None
            ),
        }

    return {
        "matched_pair_count": total_count,

        "fully_eligible_pair_count": sum(
            item["status"]
            == "all_metric_inputs_eligible"

            for item in assessments
        ),

        "partially_eligible_pair_count": sum(
            item["status"]
            == "partially_eligible"

            for item in assessments
        ),

        "ineligible_pair_count": sum(
            item["status"]
            == "no_eligible_metrics"

            for item in assessments
        ),

        "changed_reference_count": sum(
            item["reference_compatibility"]["status"]
            == "changed_reference"

            for item in assessments
        ),

        "changed_relevance_count": sum(
            item["relevance_compatibility"]["status"]
            == "changed_relevance_labels"

            for item in assessments
        ),

        "changed_context_content_count": sum(
            item["context_consistency"]["status"]
            == "changed_context_content"

            for item in assessments
        ),

        "metric_summary": metric_summary,
    }
