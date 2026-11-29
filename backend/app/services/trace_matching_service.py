
from collections import defaultdict
from typing import Any


def get_field(
    trace: Any,
    field: str,
    default: Any = None,
) -> Any:

    if isinstance(trace, dict):
        return trace.get(field, default)

    return getattr(trace, field, default)


def normalize_question(question: str) -> str:

    if not isinstance(question, str):
        raise ValueError(
            "Question must be a string"
        )

    normalized = " ".join(question.split())

    if not normalized:
        raise ValueError(
            "Question must not be blank"
        )

    return normalized


def get_trace_metadata(trace: Any) -> dict:

    metadata = get_field(
        trace,
        "trace_metadata",
    )

    if metadata is None:

        metadata = get_field(
            trace,
            "metadata",
            {},
        )

    if not isinstance(metadata, dict):

        raise ValueError(
            "Trace metadata must be an object"
        )

    return metadata


def get_benchmark_id(trace: Any) -> str | None:

    metadata = get_trace_metadata(trace)

    if "benchmark_id" not in metadata:
        return None

    benchmark_id = metadata["benchmark_id"]

    if not isinstance(benchmark_id, str):

        raise ValueError(
            "Benchmark ID must be a string"
        )

    if not benchmark_id.strip():

        raise ValueError(
            "Benchmark ID must not be blank"
        )

    if benchmark_id != benchmark_id.strip():

        raise ValueError(
            "Benchmark ID must not contain "
            "leading or trailing whitespace"
        )

    return benchmark_id


def prepare_trace(trace: Any) -> dict:

    trace_id = get_field(trace, "id")

    if (
        isinstance(trace_id, bool)
        or not isinstance(trace_id, int)
        or trace_id <= 0
    ):

        raise ValueError(
            "Trace ID must be a positive integer"
        )

    question = get_field(trace, "question")

    normalized_question = normalize_question(
        question
    )

    benchmark_id = get_benchmark_id(trace)

    if benchmark_id is not None:

        matching_key = (
            "benchmark_id",
            benchmark_id,
        )

    else:

        matching_key = (
            "exact_question",
            normalized_question,
        )

    return {
        "trace_id": trace_id,
        "question": question,
        "normalized_question": normalized_question,
        "benchmark_id": benchmark_id,
        "matching_key": matching_key,
    }


def build_trace_index(
    traces: list,
    side: str,
) -> tuple[dict, list]:

    if not isinstance(traces, list):

        raise ValueError(
            f"{side} traces must be a list"
        )

    index = defaultdict(list)

    invalid_traces = []

    seen_ids = set()

    for trace in traces:

        trace_id = get_field(trace, "id")

        if (
            isinstance(trace_id, bool)
            or not isinstance(trace_id, int)
            or trace_id <= 0
        ):

            raise ValueError(
                f"{side} trace IDs must be "
                "positive integers"
            )

        if trace_id in seen_ids:

            raise ValueError(
                f"Duplicate trace ID in "
                f"{side}: {trace_id}"
            )

        seen_ids.add(trace_id)

        try:

            prepared = prepare_trace(trace)

        except ValueError as error:

            invalid_traces.append(
                {
                    "side": side,
                    "trace_id": trace_id,
                    "reason": str(error),
                }
            )

            continue

        index[
            prepared["matching_key"]
        ].append(prepared)

    return dict(index), invalid_traces


def serialize_unmatched(trace: dict) -> dict:

    return {
        "trace_id": trace["trace_id"],
        "question": trace["question"],
        "benchmark_id": trace["benchmark_id"],
    }


def create_matched_pair(
    baseline: dict,
    optimized: dict,
    method: str,
) -> dict:

    return {
        "baseline_trace_id": baseline["trace_id"],
        "optimized_trace_id": optimized["trace_id"],
        "question": baseline["question"],
        "optimized_question": optimized["question"],
        "benchmark_id": baseline["benchmark_id"],
        "matching_method": method,
    }


def calculate_coverage(
    matched_count: int,
    total_count: int,
) -> float | None:

    if total_count == 0:
        return None

    return round(
        matched_count / total_count,
        4,
    )


def match_external_traces(
    baseline_traces: list,
    optimized_traces: list,
) -> dict:

    baseline_index, baseline_invalid = (
        build_trace_index(
            baseline_traces,
            "baseline",
        )
    )

    optimized_index, optimized_invalid = (
        build_trace_index(
            optimized_traces,
            "optimized",
        )
    )

    matched_pairs = []

    removed_traces = []

    added_traces = []

    ambiguous_groups = []

    conflicting_pairs = []

    matching_keys = sorted(
        set(baseline_index)
        | set(optimized_index)
    )

    for key in matching_keys:

        method, value = key

        baseline_group = baseline_index.get(
            key,
            [],
        )

        optimized_group = optimized_index.get(
            key,
            [],
        )

        if (
            len(baseline_group) > 1
            or len(optimized_group) > 1
        ):

            ambiguous_groups.append(
                {
                    "matching_method": method,
                    "matching_value": value,
                    "baseline_trace_ids": sorted(
                        item["trace_id"]
                        for item in baseline_group
                    ),
                    "optimized_trace_ids": sorted(
                        item["trace_id"]
                        for item in optimized_group
                    ),
                    "reason": (
                        "Matching key is not unique"
                    ),
                }
            )

            continue

        if not optimized_group:

            removed_traces.append(
                serialize_unmatched(
                    baseline_group[0]
                )
            )

            continue

        if not baseline_group:

            added_traces.append(
                serialize_unmatched(
                    optimized_group[0]
                )
            )

            continue

        baseline = baseline_group[0]

        optimized = optimized_group[0]

        if (
            baseline["normalized_question"]
            != optimized["normalized_question"]
        ):

            conflicting_pairs.append(
                {
                    "baseline_trace_id": (
                        baseline["trace_id"]
                    ),
                    "optimized_trace_id": (
                        optimized["trace_id"]
                    ),
                    "benchmark_id": (
                        baseline["benchmark_id"]
                    ),
                    "baseline_question": (
                        baseline["question"]
                    ),
                    "optimized_question": (
                        optimized["question"]
                    ),
                    "reason": (
                        "Same benchmark ID has "
                        "different questions"
                    ),
                }
            )

            continue

        matched_pairs.append(
            create_matched_pair(
                baseline,
                optimized,
                method,
            )
        )

    matched_pairs.sort(
        key=lambda pair: pair["baseline_trace_id"]
    )

    removed_traces.sort(
        key=lambda trace: trace["trace_id"]
    )

    added_traces.sort(
        key=lambda trace: trace["trace_id"]
    )

    conflicting_pairs.sort(
        key=lambda pair: pair["baseline_trace_id"]
    )

    invalid_traces = (
        baseline_invalid + optimized_invalid
    )

    baseline_count = len(baseline_traces)

    optimized_count = len(optimized_traces)

    matched_count = len(matched_pairs)

    ambiguous_baseline_count = sum(
        len(group["baseline_trace_ids"])
        for group in ambiguous_groups
    )

    ambiguous_optimized_count = sum(
        len(group["optimized_trace_ids"])
        for group in ambiguous_groups
    )

    benchmark_id_match_count = sum(
        pair["matching_method"] == "benchmark_id"
        for pair in matched_pairs
    )

    question_match_count = sum(
        pair["matching_method"] == "exact_question"
        for pair in matched_pairs
    )

    complete_matching = (
        baseline_count > 0
        and baseline_count == optimized_count
        and matched_count == baseline_count
    )

    if matched_count == 0:

        status = "no_matches"

    elif complete_matching:

        status = "complete_matching"

    else:

        status = "partial_matching"

    return {
        "method": "deterministic_trace_matching",
        "status": status,
        "baseline_trace_count": baseline_count,
        "optimized_trace_count": optimized_count,
        "matched_count": matched_count,
        "removed_count": len(removed_traces),
        "added_count": len(added_traces),
        "ambiguous_group_count": len(
            ambiguous_groups
        ),
        "ambiguous_baseline_count": (
            ambiguous_baseline_count
        ),
        "ambiguous_optimized_count": (
            ambiguous_optimized_count
        ),
        "conflicting_pair_count": len(
            conflicting_pairs
        ),
        "invalid_trace_count": len(
            invalid_traces
        ),
        "invalid_baseline_count": len(
            baseline_invalid
        ),
        "invalid_optimized_count": len(
            optimized_invalid
        ),
        "benchmark_id_match_count": (
            benchmark_id_match_count
        ),
        "question_match_count": (
            question_match_count
        ),
        "baseline_matching_coverage": (
            calculate_coverage(
                matched_count,
                baseline_count,
            )
        ),
        "optimized_matching_coverage": (
            calculate_coverage(
                matched_count,
                optimized_count,
            )
        ),
        "complete_matching": complete_matching,
        "matched_pairs": matched_pairs,
        "removed_traces": removed_traces,
        "added_traces": added_traces,
        "ambiguous_groups": ambiguous_groups,
        "conflicting_pairs": conflicting_pairs,
        "invalid_traces": invalid_traces,
        "limitations": [
            (
                "Matching establishes question identity, "
                "not full benchmark comparability."
            ),
            (
                "Reference answers and relevance labels "
                "require separate compatibility checks."
            ),
            (
                "Semantic paraphrases are not "
                "automatically matched."
            ),
            (
                "Traces with benchmark IDs are not "
                "matched to traces without benchmark IDs."
            ),
        ],
    }
