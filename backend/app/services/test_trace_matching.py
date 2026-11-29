
from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.services.trace_matching_service import (
    normalize_question,
    get_benchmark_id,
    match_external_traces,
)


def make_trace(
    trace_id,
    question="What is the attendance requirement?",
    benchmark_id=None,
    **overrides,
):

    trace = {
        "id": trace_id,
        "question": question,
        "metadata": {},
    }

    if benchmark_id is not None:

        trace["metadata"]["benchmark_id"] = (
            benchmark_id
        )

    trace.update(overrides)

    return trace


@pytest.mark.parametrize(
    "question,expected",
    [
        ("Hello world", "Hello world"),
        ("  Hello world  ", "Hello world"),
        ("Hello   world", "Hello world"),
        ("Hello\tworld", "Hello world"),
        ("Hello\nworld", "Hello world"),
        ("What is 75%?", "What is 75%?"),
    ],
)
def test_question_normalization(
    question,
    expected,
):

    assert normalize_question(question) == expected


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_invalid_question(question):

    with pytest.raises(ValueError):

        normalize_question(question)


def test_exact_question_matching():

    result = match_external_traces(
        [make_trace(1)],
        [make_trace(101)],
    )

    assert result["matched_count"] == 1

    assert result["question_match_count"] == 1

    assert result["matched_pairs"][0][
        "matching_method"
    ] == "exact_question"


def test_benchmark_id_matching():

    result = match_external_traces(
        [make_trace(1, benchmark_id="ATT-001")],
        [make_trace(101, benchmark_id="ATT-001")],
    )

    assert result["matched_count"] == 1

    assert result["benchmark_id_match_count"] == 1

    assert result["matched_pairs"][0][
        "benchmark_id"
    ] == "ATT-001"


def test_whitespace_matching():

    result = match_external_traces(
        [make_trace(1, "What is attendance?")],
        [make_trace(101, " What   is attendance? ")],
    )

    assert result["matched_count"] == 1


@pytest.mark.parametrize(
    "baseline_question,optimized_question",
    [
        ("What is attendance?", "what is attendance?"),
        ("What is attendance?", "What is attendance!"),
        ("Is attendance 75%?", "Is attendance 85%?"),
        ("Minimum attendance?", "Maximum attendance?"),
        ("Is attendance required?", "Is attendance not required?"),
    ],
)
def test_different_questions_not_matched(
    baseline_question,
    optimized_question,
):

    result = match_external_traces(
        [make_trace(1, baseline_question)],
        [make_trace(101, optimized_question)],
    )

    assert result["matched_count"] == 0
    assert result["removed_count"] == 1
    assert result["added_count"] == 1


def test_same_id_changed_question_conflict():

    result = match_external_traces(
        [
            make_trace(
                1,
                "What is the hostel fee?",
                "Q-001",
            )
        ],
        [
            make_trace(
                101,
                "What is the transport fee?",
                "Q-001",
            )
        ],
    )

    assert result["matched_count"] == 0
    assert result["conflicting_pair_count"] == 1

    conflict = result["conflicting_pairs"][0]

    assert conflict["baseline_trace_id"] == 1
    assert conflict["optimized_trace_id"] == 101
    assert conflict["benchmark_id"] == "Q-001"


def test_different_benchmark_ids_not_matched():

    result = match_external_traces(
        [make_trace(1, benchmark_id="A")],
        [make_trace(101, benchmark_id="B")],
    )

    assert result["matched_count"] == 0
    assert result["removed_count"] == 1
    assert result["added_count"] == 1


@pytest.mark.parametrize(
    "baseline_id,optimized_id",
    [
        ("Q-001", None),
        (None, "Q-001"),
    ],
)
def test_one_sided_benchmark_id(
    baseline_id,
    optimized_id,
):

    result = match_external_traces(
        [
            make_trace(
                1,
                benchmark_id=baseline_id,
            )
        ],
        [
            make_trace(
                101,
                benchmark_id=optimized_id,
            )
        ],
    )

    assert result["matched_count"] == 0


def test_duplicate_baseline_questions():

    result = match_external_traces(
        [
            make_trace(1),
            make_trace(2),
        ],
        [make_trace(101)],
    )

    assert result["matched_count"] == 0
    assert result["ambiguous_group_count"] == 1
    assert result["ambiguous_baseline_count"] == 2
    assert result["ambiguous_optimized_count"] == 1


def test_duplicate_optimized_questions():

    result = match_external_traces(
        [make_trace(1)],
        [
            make_trace(101),
            make_trace(102),
        ],
    )

    assert result["matched_count"] == 0
    assert result["ambiguous_group_count"] == 1
    assert result["ambiguous_optimized_count"] == 2


def test_duplicate_benchmark_ids():

    result = match_external_traces(
        [
            make_trace(1, benchmark_id="A"),
            make_trace(2, benchmark_id="A"),
        ],
        [
            make_trace(101, benchmark_id="A")
        ],
    )

    assert result["matched_count"] == 0
    assert result["ambiguous_group_count"] == 1

    group = result["ambiguous_groups"][0]

    assert group["matching_method"] == "benchmark_id"
    assert group["matching_value"] == "A"


def test_duplicate_questions_with_unique_ids():

    result = match_external_traces(
        [
            make_trace(1, benchmark_id="A"),
            make_trace(2, benchmark_id="B"),
        ],
        [
            make_trace(101, benchmark_id="B"),
            make_trace(102, benchmark_id="A"),
        ],
    )

    assert result["matched_count"] == 2
    assert result["ambiguous_group_count"] == 0

    assert [
        (
            pair["baseline_trace_id"],
            pair["optimized_trace_id"],
        )
        for pair in result["matched_pairs"]
    ] == [
        (1, 102),
        (2, 101),
    ]


def test_duplicate_key_without_counterpart():

    result = match_external_traces(
        [
            make_trace(1),
            make_trace(2),
        ],
        [],
    )

    assert result["ambiguous_group_count"] == 1
    assert result["ambiguous_baseline_count"] == 2
    assert result["removed_count"] == 0


@pytest.mark.parametrize(
    "benchmark_id",
    [
        "",
        "   ",
        123,
        True,
        None,
        [],
        {},
        " Q-001",
        "Q-001 ",
    ],
)
def test_invalid_benchmark_ids(benchmark_id):

    baseline = [
        make_trace(
            1,
            metadata={
                "benchmark_id": benchmark_id
            },
        )
    ]

    result = match_external_traces(
        baseline,
        [make_trace(101)],
    )

    assert result["matched_count"] == 0
    assert result["invalid_trace_count"] == 1
    assert result["invalid_baseline_count"] == 1

    assert result["invalid_traces"][0][
        "trace_id"
    ] == 1


@pytest.mark.parametrize(
    "metadata",
    [
        [],
        "invalid",
        123,
        True,
        None,
    ],
)
def test_invalid_metadata(metadata):

    result = match_external_traces(
        [
            make_trace(
                1,
                metadata=metadata,
            )
        ],
        [make_trace(101)],
    )

    assert result["invalid_trace_count"] == 1
    assert result["matched_count"] == 0


@pytest.mark.parametrize(
    "trace_id",
    [
        0,
        -1,
        True,
        None,
        "1",
        1.5,
    ],
)
def test_invalid_database_trace_id(trace_id):

    with pytest.raises(ValueError):

        match_external_traces(
            [make_trace(trace_id)],
            [make_trace(101)],
        )


def test_duplicate_database_trace_ids():

    with pytest.raises(
        ValueError,
        match="Duplicate trace ID",
    ):

        match_external_traces(
            [
                make_trace(1, "Question A"),
                make_trace(1, "Question B"),
            ],
            [make_trace(101)],
        )


def test_complete_matching():

    result = match_external_traces(
        [
            make_trace(1, "Question A"),
            make_trace(2, "Question B"),
        ],
        [
            make_trace(101, "Question B"),
            make_trace(102, "Question A"),
        ],
    )

    assert result["status"] == "complete_matching"
    assert result["complete_matching"] is True
    assert result["matched_count"] == 2

    assert result[
        "baseline_matching_coverage"
    ] == 1.0

    assert result[
        "optimized_matching_coverage"
    ] == 1.0


def test_partial_matching():

    result = match_external_traces(
        [
            make_trace(1, "Question A"),
            make_trace(2, "Question B"),
            make_trace(3, "Question C"),
        ],
        [
            make_trace(101, "Question A"),
            make_trace(102, "Question D"),
        ],
    )

    assert result["status"] == "partial_matching"
    assert result["complete_matching"] is False
    assert result["matched_count"] == 1
    assert result["removed_count"] == 2
    assert result["added_count"] == 1

    assert result[
        "baseline_matching_coverage"
    ] == 0.3333

    assert result[
        "optimized_matching_coverage"
    ] == 0.5


def test_no_matching():

    result = match_external_traces(
        [make_trace(1, "Question A")],
        [make_trace(101, "Question B")],
    )

    assert result["status"] == "no_matches"
    assert result["matched_count"] == 0
    assert result["complete_matching"] is False

    assert result[
        "baseline_matching_coverage"
    ] == 0.0

    assert result[
        "optimized_matching_coverage"
    ] == 0.0


def test_both_runs_empty():

    result = match_external_traces([], [])

    assert result["matched_count"] == 0
    assert result["status"] == "no_matches"
    assert result["complete_matching"] is False

    assert result[
        "baseline_matching_coverage"
    ] is None

    assert result[
        "optimized_matching_coverage"
    ] is None


def test_empty_baseline():

    result = match_external_traces(
        [],
        [make_trace(101)],
    )

    assert result["added_count"] == 1
    assert result["removed_count"] == 0

    assert result[
        "baseline_matching_coverage"
    ] is None

    assert result[
        "optimized_matching_coverage"
    ] == 0.0


def test_empty_optimized_run():

    result = match_external_traces(
        [make_trace(1)],
        [],
    )

    assert result["removed_count"] == 1
    assert result["added_count"] == 0

    assert result[
        "baseline_matching_coverage"
    ] == 0.0

    assert result[
        "optimized_matching_coverage"
    ] is None


def test_database_style_objects():

    baseline = SimpleNamespace(
        id=1,
        question="Question A",
        trace_metadata={
            "benchmark_id": "Q-001"
        },
    )

    optimized = SimpleNamespace(
        id=101,
        question="Question A",
        trace_metadata={
            "benchmark_id": "Q-001"
        },
    )

    result = match_external_traces(
        [baseline],
        [optimized],
    )

    assert result["matched_count"] == 1
    assert result["benchmark_id_match_count"] == 1


def test_metadata_field_precedence():

    trace = {
        "trace_metadata": {
            "benchmark_id": "DATABASE-ID"
        },
        "metadata": {
            "benchmark_id": "OTHER-ID"
        },
    }

    assert get_benchmark_id(trace) == "DATABASE-ID"


def test_reference_changes_do_not_change_identity():

    result = match_external_traces(
        [
            make_trace(
                1,
                reference_answer="75%",
            )
        ],
        [
            make_trace(
                101,
                reference_answer="85%",
            )
        ],
    )

    assert result["matched_count"] == 1

    assert result["complete_matching"] is True


def test_relevance_changes_do_not_change_identity():

    result = match_external_traces(
        [
            make_trace(
                1,
                relevant_context_ids=["doc-1"],
            )
        ],
        [
            make_trace(
                101,
                relevant_context_ids=["doc-2"],
            )
        ],
    )

    assert result["matched_count"] == 1


def test_input_traces_not_modified():

    baseline = [
        make_trace(1, benchmark_id="Q-001")
    ]

    optimized = [
        make_trace(101, benchmark_id="Q-001")
    ]

    baseline_before = deepcopy(baseline)

    optimized_before = deepcopy(optimized)

    match_external_traces(
        baseline,
        optimized,
    )

    assert baseline == baseline_before

    assert optimized == optimized_before


def test_matching_independent_of_input_order():

    baseline = [
        make_trace(1, "Question A"),
        make_trace(2, "Question B"),
    ]

    optimized = [
        make_trace(101, "Question B"),
        make_trace(102, "Question A"),
    ]

    first = match_external_traces(
        baseline,
        optimized,
    )

    second = match_external_traces(
        list(reversed(baseline)),
        list(reversed(optimized)),
    )

    assert first == second


def test_matching_is_repeatable():

    baseline = [make_trace(1)]

    optimized = [make_trace(101)]

    first = match_external_traces(
        baseline,
        optimized,
    )

    second = match_external_traces(
        baseline,
        optimized,
    )

    assert first == second


def test_all_traces_accounted_for():

    baseline = [
        make_trace(1, "Matched"),
        make_trace(2, "Removed"),
        make_trace(3, "Duplicate"),
        make_trace(4, "Duplicate"),
        make_trace(5, "Original", "CONFLICT"),
        make_trace(
            6,
            metadata={"benchmark_id": ""},
        ),
    ]

    optimized = [
        make_trace(101, "Matched"),
        make_trace(102, "Added"),
        make_trace(103, "Duplicate"),
        make_trace(104, "Changed", "CONFLICT"),
    ]

    result = match_external_traces(
        baseline,
        optimized,
    )

    baseline_accounted = (
        result["matched_count"]
        + result["removed_count"]
        + result["ambiguous_baseline_count"]
        + result["conflicting_pair_count"]
        + result["invalid_baseline_count"]
    )

    optimized_accounted = (
        result["matched_count"]
        + result["added_count"]
        + result["ambiguous_optimized_count"]
        + result["conflicting_pair_count"]
        + result["invalid_optimized_count"]
    )

    assert baseline_accounted == len(baseline)
    assert optimized_accounted == len(optimized)


@pytest.mark.parametrize(
    "invalid_traces",
    [
        None,
        {},
        "invalid",
        (),
    ],
)
def test_invalid_trace_collection(invalid_traces):

    with pytest.raises(ValueError):

        match_external_traces(
            invalid_traces,
            [],
        )


def test_large_matching_dataset():

    baseline = [
        make_trace(
            index + 1,
            f"Question {index}",
            f"BENCHMARK-{index}",
        )
        for index in range(1000)
    ]

    optimized = [
        make_trace(
            index + 1001,
            f"Question {index}",
            f"BENCHMARK-{index}",
        )
        for index in reversed(range(1000))
    ]

    result = match_external_traces(
        baseline,
        optimized,
    )

    assert result["matched_count"] == 1000
    assert result["complete_matching"] is True

    assert result["benchmark_id_match_count"] == 1000

    assert result[
        "baseline_matching_coverage"
    ] == 1.0

    assert result[
        "optimized_matching_coverage"
    ] == 1.0
