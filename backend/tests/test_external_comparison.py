from types import SimpleNamespace

import pytest

from app.services.external_comparison_service import (
    compare_external_runs,
)


def make_trace(
    trace_id,
    question="What is the attendance requirement?",
    optimized=False,
    benchmark_id="attendance",
):

    return SimpleNamespace(
        id=trace_id,

        question=question,

        generated_answer=(
            "75 percent"
            if optimized
            else "50 percent"
        ),

        reference_answer="75 percent",

        retrieved_contexts=(
            [
                {
                    "id": "attendance-policy",
                    "text": (
                        "The minimum attendance "
                        "requirement is 75 percent."
                    ),
                }
            ]
            if optimized
            else [
                {
                    "id": "library-policy",
                    "text": (
                        "The library closes at 6 PM."
                    ),
                }
            ]
        ),

        relevant_context_ids=[
            "attendance-policy"
        ],

        citation_ids=[
            "attendance-policy"
        ],

        generation_time_seconds=(
            0.8 if optimized else 1.5
        ),

        trace_metadata={
            "benchmark_id": benchmark_id
        },
    )


def make_run(
    run_id,
    traces,
    project_id=1,
):

    return SimpleNamespace(
        id=run_id,

        project_id=project_id,

        source_name=f"Run {run_id}",

        traces=traces,
    )


def compare_without_ai(
    baseline,
    optimized,
):

    return compare_external_runs(
        baseline,
        optimized,
        include_semantic=False,
        include_faithfulness=False,
    )


def test_complete_comparison_pipeline():

    baseline = make_run(
        1,
        [make_trace(1)],
    )

    optimized = make_run(
        2,
        [make_trace(2, optimized=True)],
    )

    result = compare_without_ai(
        baseline,
        optimized,
    )

    assert result["matching"][
        "matched_count"
    ] == 1

    metrics = result[
        "metric_comparison"
    ]["summary"]["metrics"]

    assert metrics["recall_at_k"][
        "baseline_mean"
    ] == 0

    assert metrics["recall_at_k"][
        "optimized_mean"
    ] == 1

    assert metrics["exact_match"][
        "optimized_mean"
    ] == 1

    assert metrics["citation_validity"][
        "direction"
    ] == "improved"

    assert result[
        "deployment_readiness_assessed"
    ] is False


def test_failure_resolution_integration():

    result = compare_without_ai(
        make_run(1, [make_trace(1)]),
        make_run(
            2,
            [make_trace(2, optimized=True)],
        ),
    )

    transitions = result[
        "failure_resolution"
    ]["pairs"][0]["transitions"]

    assert transitions[
        "retrieval_failure"
    ]["status"] == "resolved"

    assert transitions[
        "citation_failure"
    ]["status"] == "resolved"


def test_recommendation_validation_integration():

    result = compare_without_ai(
        make_run(1, [make_trace(1)]),
        make_run(
            2,
            [make_trace(2, optimized=True)],
        ),
    )

    validations = result[
        "recommendation_validation"
    ]["validations"]

    recall_targets = [
        item
        for item in validations
        if item["metric"] == "recall_at_k"
    ]

    assert recall_targets

    assert any(
        item["status"] == "target_achieved"
        for item in recall_targets
    )


def test_missing_ai_evidence_not_zero():

    result = compare_without_ai(
        make_run(1, [make_trace(1)]),
        make_run(
            2,
            [make_trace(2, optimized=True)],
        ),
    )

    metrics = result[
        "metric_comparison"
    ]["summary"]["metrics"]

    for metric in (
        "semantic_similarity",
        "faithfulness_score",
    ):

        assert metrics[metric][
            "baseline_mean"
        ] is None

        assert metrics[metric][
            "optimized_mean"
        ] is None

        assert metrics[metric][
            "comparable_pair_count"
        ] == 0


def test_insufficient_evidence_verdict():

    result = compare_without_ai(
        make_run(1, [make_trace(1)]),
        make_run(
            2,
            [make_trace(2, optimized=True)],
        ),
    )

    assert result[
        "optimization_verdict"
    ]["verdict"] == "insufficient_evidence"


def test_latency_excluded():

    result = compare_without_ai(
        make_run(1, [make_trace(1)]),
        make_run(
            2,
            [make_trace(2, optimized=True)],
        ),
    )

    latency = result[
        "metric_comparison"
    ]["summary"]["metrics"][
        "generation_time_seconds"
    ]

    assert latency[
        "comparable_pair_count"
    ] == 0

    assert latency["direction"] == (
        "not_comparable"
    )


def test_changed_reference_excluded():

    before = make_trace(1)

    after = make_trace(
        2,
        optimized=True,
    )

    after.reference_answer = "80 percent"

    result = compare_without_ai(
        make_run(1, [before]),
        make_run(2, [after]),
    )

    exact = result[
        "metric_comparison"
    ]["summary"]["metrics"]["exact_match"]

    assert exact[
        "comparable_pair_count"
    ] == 0


def test_unmatched_questions():

    before = make_trace(1)

    after = make_trace(
        2,
        question="What is the hostel fee?",
        benchmark_id="hostel",
    )

    result = compare_without_ai(
        make_run(1, [before]),
        make_run(2, [after]),
    )

    assert result["matching"][
        "matched_count"
    ] == 0

    assert result[
        "optimization_verdict"
    ]["verdict"] == "insufficient_evidence"


def test_same_run_rejected():

    run = make_run(
        1,
        [make_trace(1)],
    )

    with pytest.raises(ValueError):

        compare_without_ai(run, run)


def test_cross_project_rejected():

    before = make_run(
        1,
        [make_trace(1)],
        project_id=1,
    )

    after = make_run(
        2,
        [make_trace(2)],
        project_id=2,
    )

    with pytest.raises(ValueError):

        compare_without_ai(
            before,
            after,
        )


def test_empty_run_rejected():

    with pytest.raises(ValueError):

        compare_without_ai(
            make_run(1, []),
            make_run(2, [make_trace(2)]),
        )


@pytest.mark.parametrize(
    "k",
    [0, -1, 101, True, 1.5],
)
def test_invalid_k_rejected(k):

    with pytest.raises(ValueError):

        compare_external_runs(
            make_run(1, [make_trace(1)]),

            make_run(2, [make_trace(2)]),

            k=k,

            include_semantic=False,

            include_faithfulness=False,
        )