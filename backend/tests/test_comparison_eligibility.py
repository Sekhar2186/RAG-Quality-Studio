
from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.services.comparison_eligibility_service import (
    METRIC_NAMES,
    is_valid_latency,
    has_retrieved_contexts,
    assess_pair_eligibility,
    summarize_comparison_eligibility,
)


RETRIEVAL_METRICS = (
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
)


def make_trace(trace_id=1, **overrides):

    trace = {
        "id": trace_id,
        "question": "What is the attendance requirement?",
        "generated_answer": "Attendance must be 75%.",
        "reference_answer": "Attendance must be 75%.",
        "retrieved_contexts": [
            {
                "id": "doc-1",
                "text": "Attendance must be 75%.",
            }
        ],
        "relevant_context_ids": ["doc-1"],
        "citation_ids": ["doc-1"],
        "generation_time_seconds": 1.2,
        "metadata": {
            "benchmark_id": "ATT-001"
        },
    }

    trace.update(overrides)

    return trace


def compare(**overrides):

    return assess_pair_eligibility(
        make_trace(1),
        make_trace(101, **overrides),
    )


def eligible(result, metric):

    return result["metric_eligibility"][
        metric
    ]["eligible"]


def test_all_metric_inputs_eligible():

    result = compare()

    assert result["eligible_metric_count"] == 8
    assert result["ineligible_metric_count"] == 0

    assert result["status"] == (
        "all_metric_inputs_eligible"
    )

    assert set(result["eligible_metrics"]) == set(
        METRIC_NAMES
    )


def test_changed_reference():

    result = compare(
        reference_answer="Attendance must be 85%."
    )

    assert result[
        "reference_compatibility"
    ]["status"] == "changed_reference"

    assert not eligible(result, "exact_match")
    assert not eligible(result, "semantic_similarity")

    for metric in RETRIEVAL_METRICS:

        assert eligible(result, metric)


@pytest.mark.parametrize(
    "reference",
    [None, "", "   ", 75],
)
def test_missing_or_invalid_reference(reference):

    result = compare(
        reference_answer=reference
    )

    assert result[
        "reference_compatibility"
    ]["status"] == "missing_reference"

    assert not eligible(result, "exact_match")
    assert not eligible(result, "semantic_similarity")


def test_reference_formatting_change():

    result = compare(
        reference_answer="Attendance must be 75%. "
    )

    assert result[
        "reference_compatibility"
    ]["status"] == "changed_reference"


def test_changed_relevance_labels():

    result = compare(
        relevant_context_ids=["doc-2"]
    )

    relevance = result[
        "relevance_compatibility"
    ]

    assert relevance["status"] == (
        "changed_relevance_labels"
    )

    assert relevance[
        "removed_relevant_ids"
    ] == ["doc-1"]

    assert relevance[
        "added_relevant_ids"
    ] == ["doc-2"]

    for metric in RETRIEVAL_METRICS:

        assert not eligible(result, metric)

    assert eligible(result, "exact_match")


def test_relevance_label_order_independent():

    baseline = make_trace(
        1,
        relevant_context_ids=[
            "doc-1",
            "doc-2",
        ],
    )

    optimized = make_trace(
        101,
        relevant_context_ids=[
            "doc-2",
            "doc-1",
        ],
    )

    result = assess_pair_eligibility(
        baseline,
        optimized,
    )

    assert result[
        "relevance_compatibility"
    ]["compatible"] is True


def test_duplicate_relevance_labels():

    result = compare(
        relevant_context_ids=[
            "doc-1",
            "doc-1",
        ]
    )

    assert result[
        "relevance_compatibility"
    ]["compatible"] is True


@pytest.mark.parametrize(
    "labels",
    [
        None,
        [],
        [""],
        ["   "],
        [123],
        "doc-1",
    ],
)
def test_missing_or_invalid_relevance_labels(labels):

    result = compare(
        relevant_context_ids=labels
    )

    assert result[
        "relevance_compatibility"
    ]["status"] == "missing_relevance_labels"

    for metric in RETRIEVAL_METRICS:

        assert not eligible(result, metric)


def test_missing_retrieval():

    result = compare(
        retrieved_contexts=None
    )

    for metric in RETRIEVAL_METRICS:

        assert not eligible(result, metric)

    assert not eligible(
        result,
        "citation_validity",
    )

    assert not eligible(
        result,
        "faithfulness_score",
    )

    assert eligible(result, "exact_match")


def test_empty_retrieval():

    result = compare(
        retrieved_contexts=[]
    )

    for metric in RETRIEVAL_METRICS:

        assert eligible(result, metric)

    assert eligible(
        result,
        "citation_validity",
    )

    assert not eligible(
        result,
        "faithfulness_score",
    )


@pytest.mark.parametrize(
    "contexts",
    [
        {},
        "invalid",
        [{"id": "", "text": "Evidence"}],
        [{"id": "doc-1", "text": ""}],
        [{"id": "doc-1"}],
        [{"text": "Evidence"}],
        [
            {"id": "doc-1", "text": "First"},
            {"id": "doc-1", "text": "Second"},
        ],
    ],
)
def test_invalid_retrieved_contexts(contexts):

    trace = make_trace(
        retrieved_contexts=contexts
    )

    assert has_retrieved_contexts(trace) is False

    result = compare(
        retrieved_contexts=contexts
    )

    assert not eligible(
        result,
        "recall_at_k",
    )

    assert not eligible(
        result,
        "faithfulness_score",
    )


def test_changed_context_content():

    result = compare(
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "Attendance must be 85%.",
            }
        ]
    )

    consistency = result[
        "context_consistency"
    ]

    assert consistency["status"] == (
        "changed_context_content"
    )

    assert consistency[
        "changed_context_ids"
    ] == ["doc-1"]

    for metric in RETRIEVAL_METRICS:

        assert not eligible(result, metric)

    assert eligible(result, "exact_match")


def test_shared_contexts_consistent():

    result = compare()

    consistency = result[
        "context_consistency"
    ]

    assert consistency["status"] == (
        "shared_contexts_consistent"
    )

    assert consistency[
        "shared_context_count"
    ] == 1


def test_no_shared_contexts():

    result = compare(
        retrieved_contexts=[
            {
                "id": "doc-2",
                "text": "Other evidence",
            }
        ]
    )

    consistency = result[
        "context_consistency"
    ]

    assert consistency["status"] == (
        "no_shared_contexts"
    )

    assert consistency[
        "shared_context_count"
    ] == 0

    assert eligible(result, "recall_at_k")


@pytest.mark.parametrize(
    "citations",
    [
        None,
        [],
        [""],
        ["   "],
        [123],
        "doc-1",
    ],
)
def test_missing_or_invalid_citations(citations):

    result = compare(
        citation_ids=citations
    )

    assert not eligible(
        result,
        "citation_validity",
    )

    assert eligible(result, "recall_at_k")


def test_nonexistent_citation_is_measurable():

    result = compare(
        citation_ids=["nonexistent-document"]
    )

    assert eligible(
        result,
        "citation_validity",
    )


@pytest.mark.parametrize(
    "latency",
    [0, 0.1, 1, 10.5],
)
def test_valid_latency(latency):

    assert is_valid_latency(latency) is True

    result = compare(
        generation_time_seconds=latency
    )

    assert eligible(
        result,
        "generation_time_seconds",
    )


@pytest.mark.parametrize(
    "latency",
    [
        None,
        -1,
        True,
        False,
        "1.2",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_latency(latency):

    assert is_valid_latency(latency) is False

    result = compare(
        generation_time_seconds=latency
    )

    assert not eligible(
        result,
        "generation_time_seconds",
    )


@pytest.mark.parametrize(
    "answer",
    ["", "   "],
)
def test_empty_generated_answer(answer):

    result = compare(
        generated_answer=answer
    )

    assert eligible(result, "exact_match")

    assert not eligible(
        result,
        "semantic_similarity",
    )

    assert not eligible(
        result,
        "faithfulness_score",
    )


@pytest.mark.parametrize(
    "answer",
    [None, 123],
)
def test_invalid_generated_answer(answer):

    result = compare(
        generated_answer=answer
    )

    assert not eligible(result, "exact_match")

    assert not eligible(
        result,
        "semantic_similarity",
    )

    assert not eligible(
        result,
        "faithfulness_score",
    )


def test_different_questions_rejected():

    with pytest.raises(
        ValueError,
        match="matching questions",
    ):

        compare(
            question="What is the hostel fee?"
        )


def test_different_benchmark_ids_rejected():

    with pytest.raises(
        ValueError,
        match="matching benchmark IDs",
    ):

        compare(
            metadata={
                "benchmark_id": "OTHER-ID"
            }
        )


def test_normalized_questions_accepted():

    result = compare(
        question=(
            " What is the   attendance requirement? "
        )
    )

    assert result[
        "eligible_metric_count"
    ] == 8


def test_database_objects_supported():

    baseline = make_trace(1)

    optimized = make_trace(101)

    baseline["trace_metadata"] = baseline.pop(
        "metadata"
    )

    optimized["trace_metadata"] = optimized.pop(
        "metadata"
    )

    result = assess_pair_eligibility(
        SimpleNamespace(**baseline),
        SimpleNamespace(**optimized),
    )

    assert result[
        "eligible_metric_count"
    ] == 8


def test_no_eligible_metrics():

    result = compare(
        generated_answer=None,
        reference_answer=None,
        relevant_context_ids=None,
        retrieved_contexts=None,
        citation_ids=None,
        generation_time_seconds=None,
    )

    assert result["status"] == (
        "no_eligible_metrics"
    )

    assert result["eligible_metric_count"] == 0
    assert result["ineligible_metric_count"] == 8


def test_partially_eligible_metrics():

    result = compare(
        generation_time_seconds=None
    )

    assert result["status"] == (
        "partially_eligible"
    )

    assert result["eligible_metric_count"] == 7
    assert result["ineligible_metric_count"] == 1


def test_empty_eligibility_summary():

    result = summarize_comparison_eligibility([])

    assert result["matched_pair_count"] == 0

    for metric in METRIC_NAMES:

        summary = result["metric_summary"][metric]

        assert summary["eligible_count"] == 0
        assert summary["ineligible_count"] == 0
        assert summary["total_count"] == 0
        assert summary["eligibility_rate"] is None


def test_mixed_eligibility_summary():

    assessments = [
        compare(),
        compare(reference_answer="Different"),
        compare(relevant_context_ids=["doc-2"]),
    ]

    result = summarize_comparison_eligibility(
        assessments
    )

    assert result["matched_pair_count"] == 3

    assert result[
        "fully_eligible_pair_count"
    ] == 1

    assert result[
        "partially_eligible_pair_count"
    ] == 2

    assert result[
        "changed_reference_count"
    ] == 1

    assert result[
        "changed_relevance_count"
    ] == 1

    assert result["metric_summary"][
        "exact_match"
    ]["eligible_count"] == 2

    assert result["metric_summary"][
        "recall_at_k"
    ]["eligibility_rate"] == 0.6667


def test_metric_accounting():

    assessments = [
        compare(),
        compare(citation_ids=None),
        compare(retrieved_contexts=None),
        compare(reference_answer=None),
    ]

    summary = summarize_comparison_eligibility(
        assessments
    )

    for metric in METRIC_NAMES:

        item = summary["metric_summary"][metric]

        assert (
            item["eligible_count"]
            + item["ineligible_count"]
        ) == len(assessments)


def test_changed_context_summary():

    assessment = compare(
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "Changed evidence",
            }
        ]
    )

    summary = summarize_comparison_eligibility(
        [assessment]
    )

    assert summary[
        "changed_context_content_count"
    ] == 1


def test_input_traces_not_modified():

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = deepcopy(baseline)

    after = deepcopy(optimized)

    assess_pair_eligibility(
        baseline,
        optimized,
    )

    assert baseline == before
    assert optimized == after


def test_repeatable_eligibility():

    baseline = make_trace(1)

    optimized = make_trace(101)

    first = assess_pair_eligibility(
        baseline,
        optimized,
    )

    second = assess_pair_eligibility(
        baseline,
        optimized,
    )

    assert first == second


def test_metric_reasons_are_independent():

    result = compare(
        relevant_context_ids=None
    )

    precision = result[
        "metric_eligibility"
    ]["precision_at_k"]

    recall = result[
        "metric_eligibility"
    ]["recall_at_k"]

    precision["reasons"].append(
        "test_mutation"
    )

    assert "test_mutation" not in recall["reasons"]
