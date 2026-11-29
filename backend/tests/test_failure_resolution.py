
from copy import deepcopy
from itertools import product
from types import SimpleNamespace

import pytest

from app.services.external_diagnosis_service import (
    diagnose_external_trace,
)

from app.services.comparison_eligibility_service import (
    assess_pair_eligibility,
)

from app.services.metric_comparison_service import (
    assess_configuration_compatibility,
    compare_evaluated_pair,
)

from app.services.failure_resolution_service import (
    FAILURE_SIGNALS,
    RESOLUTION_STATUSES,
    classify_resolution,
    build_signal_state,
    combine_signal_states,
    assess_failure_signals,
    compare_failure_resolution,
    summarize_failure_resolution,
)


def make_trace(trace_id, **overrides):

    values = {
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
        "trace_metadata": {
            "benchmark_id": "ATT-001"
        },
    }

    values.update(overrides)

    return SimpleNamespace(**values)


def make_result(
    trace,
    recall=1.0,
    semantic=1.0,
    ranking=None,
    verdicts=None,
    reliable=True,
):

    if verdicts is None:

        verdicts = ["supported"]

    if ranking is None:

        ranking = recall

    supported = verdicts.count(
        "supported"
    )

    contradicted = verdicts.count(
        "contradicted"
    )

    unsupported = verdicts.count(
        "not_enough_information"
    )

    faithfulness = round(
        supported / len(verdicts),
        4,
    )

    contexts = trace.retrieved_contexts

    citations = trace.citation_ids

    retrieved_ids = {
        context["id"]
        for context in (contexts or [])
    }

    citation_validity = (
        sum(
            citation in retrieved_ids
            for citation in citations
        ) / len(citations)
        if contexts is not None and citations
        else None
    )

    details = {
        "faithfulness_score": faithfulness,
        "total_claims": len(verdicts),
        "supported_claims": supported,
        "contradicted_claims": contradicted,
        "unverifiable_claims": unsupported,
        "claims": [
            {
                "claim": f"Test claim {index}",
                "verdict": verdict,
                "reason": "Synthetic test evidence",
            }
            for index, verdict in enumerate(
                verdicts,
                start=1,
            )
        ],
        "numerical_audit": {
            "status": (
                "no_discrepancy_detected"
                if reliable
                else "numerical_discrepancy"
            ),
            "requires_review": not reliable,
        },
    }

    reliability = {
        "status": (
            "provisional"
            if reliable
            else "requires_review"
        ),
        "raw_score": faithfulness,
        "diagnostic_score": (
            faithfulness if reliable else None
        ),
        "usable_for_diagnosis": reliable,
        "requires_review": not reliable,
    }

    metrics = {
        "precision_at_k": (
            round(recall / 3, 4)
            if recall is not None
            else None
        ),
        "recall_at_k": recall,
        "reciprocal_rank": ranking,
        "exact_match": 1.0,
        "citation_validity": citation_validity,
        "semantic_similarity": semantic,
        "faithfulness_score": faithfulness,
        "generation_time_seconds": 1.2,
    }

    diagnosis = diagnose_external_trace(
        trace,
        {
            **metrics,
            "faithfulness_details": details,
            "faithfulness_reliability": reliability,
        },
    )

    return {
        "trace_id": trace.id,
        "question": trace.question,
        "metrics": metrics,
        "faithfulness_details": details,
        "faithfulness_reliability": reliability,
        "diagnosis": diagnosis,
    }


def make_config(**overrides):

    config = {
        "k": 3,
        "include_semantic": True,
        "include_faithfulness": True,
        "metric_implementation_id": "test-metrics",
        "semantic_evaluator_id": "test-embedding",
        "faithfulness_evaluator_id": "test-judge",
    }

    config.update(overrides)

    return config


def make_metric_comparison(
    baseline_trace,
    optimized_trace,
    baseline_result,
    optimized_result,
    baseline_config=None,
    optimized_config=None,
):

    if baseline_config is None:

        baseline_config = make_config()

    if optimized_config is None:

        optimized_config = make_config()

    eligibility = assess_pair_eligibility(
        baseline_trace,
        optimized_trace,
    )

    configuration = assess_configuration_compatibility(
        baseline_config,
        optimized_config,
        latency_conditions_verified=True,
    )

    return compare_evaluated_pair(
        baseline_result,
        optimized_result,
        eligibility,
        configuration,
    )


def compare(
    baseline_trace=None,
    optimized_trace=None,
    baseline_result=None,
    optimized_result=None,
    baseline_config=None,
    optimized_config=None,
):

    if baseline_trace is None:

        baseline_trace = make_trace(1)

    if optimized_trace is None:

        optimized_trace = make_trace(101)

    if baseline_result is None:

        baseline_result = make_result(
            baseline_trace
        )

    if optimized_result is None:

        optimized_result = make_result(
            optimized_trace
        )

    comparison = make_metric_comparison(
        baseline_trace,
        optimized_trace,
        baseline_result,
        optimized_result,
        baseline_config,
        optimized_config,
    )

    return compare_failure_resolution(
        baseline_result,
        optimized_result,
        comparison,
    )


def transition(result, signal):

    return result["transitions"][signal]


def status(result, signal):

    return transition(
        result,
        signal,
    )["status"]


def missing_retrieval_trace(trace_id):

    return make_trace(
        trace_id,
        retrieved_contexts=[
            {
                "id": "doc-2",
                "text": "The library closes at 8 PM.",
            }
        ],
        citation_ids=["doc-2"],
    )


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (True, True, "persistent"),
        (True, False, "resolved"),
        (False, True, "newly_introduced"),
        (False, False, "no_detected_failure"),
        (True, None, "indeterminate"),
        (False, None, "indeterminate"),
        (None, True, "indeterminate"),
        (None, False, "indeterminate"),
        (None, None, "indeterminate"),
    ],
)
def test_resolution_transitions(
    before,
    after,
    expected,
):

    assert classify_resolution(
        before,
        after,
    ) == expected


@pytest.mark.parametrize(
    "before,after",
    [
        ("yes", False),
        (True, "no"),
        (1, 0),
        ([], {}),
    ],
)
def test_invalid_detection_states(
    before,
    after,
):

    with pytest.raises(ValueError):

        classify_resolution(
            before,
            after,
        )


@pytest.mark.parametrize(
    "detected,available",
    [
        (True, True),
        (False, True),
        (None, False),
    ],
)
def test_signal_evidence_availability(
    detected,
    available,
):

    state = build_signal_state(
        detected
    )

    assert state["detected"] is detected

    assert (
        state["evidence_available"]
        is available
    )


@pytest.mark.parametrize(
    "first,second",
    list(
        product(
            [True, False, None],
            repeat=2,
        )
    ),
)
def test_combined_signal_states(
    first,
    second,
):

    result = combine_signal_states(
        {
            "first": build_signal_state(first),
            "second": build_signal_state(second),
        }
    )

    if first is True or second is True:

        expected = True

    elif first is None or second is None:

        expected = None

    else:

        expected = False

    assert result["detected"] is expected


def test_healthy_pair():

    result = compare()

    assert result["signal_count"] == 9

    assert (
        result["no_detected_failure_count"]
        == 9
    )

    assert result["resolved_count"] == 0

    assert result["persistent_count"] == 0

    assert result["newly_introduced_count"] == 0

    assert result["indeterminate_count"] == 0


def test_retrieval_failure_resolved():

    baseline = missing_retrieval_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=0,
        ),
        make_result(optimized),
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "resolved"

    assert status(
        result,
        "missing_relevant_contexts",
    ) == "resolved"

    assert status(
        result,
        "retrieval_ranking_issue",
    ) == "resolved"


def test_retrieval_failure_persistent():

    baseline = missing_retrieval_trace(1)

    optimized = missing_retrieval_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=0,
        ),
        make_result(
            optimized,
            recall=0,
        ),
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "persistent"


def test_new_retrieval_failure():

    baseline = make_trace(1)

    optimized = missing_retrieval_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        make_result(
            optimized,
            recall=0,
        ),
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "newly_introduced"


def test_missing_contexts_despite_adequate_recall():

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
            "doc-1",
            "doc-2",
        ],
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "Attendance must be 75%.",
            },
            {
                "id": "doc-2",
                "text": "Additional attendance policy.",
            },
        ],
    )

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=0.5,
            ranking=1,
        ),
        make_result(optimized),
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "resolved"

    assert status(
        result,
        "missing_relevant_contexts",
    ) == "resolved"


def test_ranking_issue_independent_of_recall():

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            ranking=0.3333,
        ),
        make_result(
            optimized,
            ranking=1,
        ),
    )

    assert status(
        result,
        "retrieval_ranking_issue",
    ) == "resolved"

    assert status(
        result,
        "retrieval_failure",
    ) == "no_detected_failure"


@pytest.mark.parametrize(
    "recall,expected",
    [
        (0.4999, "persistent"),
        (0.5, "no_detected_failure"),
        (0.5001, "no_detected_failure"),
    ],
)
def test_recall_threshold_boundary(
    recall,
    expected,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=recall,
        ),
        make_result(
            optimized,
            recall=recall,
        ),
    )

    assert status(
        result,
        "retrieval_failure",
    ) == expected


@pytest.mark.parametrize(
    "ranking,expected",
    [
        (0.4999, "persistent"),
        (0.5, "no_detected_failure"),
        (0.5001, "no_detected_failure"),
    ],
)
def test_ranking_threshold_boundary(
    ranking,
    expected,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            ranking=ranking,
        ),
        make_result(
            optimized,
            ranking=ranking,
        ),
    )

    assert status(
        result,
        "retrieval_ranking_issue",
    ) == expected


@pytest.mark.parametrize(
    "semantic,expected",
    [
        (0.7499, "persistent"),
        (0.75, "no_detected_failure"),
        (0.7501, "no_detected_failure"),
    ],
)
def test_semantic_threshold_boundary(
    semantic,
    expected,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            semantic=semantic,
        ),
        make_result(
            optimized,
            semantic=semantic,
        ),
    )

    assert status(
        result,
        "low_semantic_similarity",
    ) == expected


@pytest.mark.parametrize(
    "supported,total,expected",
    [
        (3, 5, "persistent"),
        (4, 5, "no_detected_failure"),
        (5, 5, "no_detected_failure"),
    ],
)
def test_faithfulness_threshold_boundary(
    supported,
    total,
    expected,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    verdicts = (
        ["supported"] * supported
        + ["not_enough_information"]
        * (total - supported)
    )

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            verdicts=verdicts,
        ),
        make_result(
            optimized,
            verdicts=verdicts,
        ),
    )

    assert status(
        result,
        "low_faithfulness",
    ) == expected


def test_unsupported_claim_above_threshold():

    baseline = make_trace(1)

    optimized = make_trace(101)

    verdicts = (
        ["supported"] * 9
        + ["not_enough_information"]
    )

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            verdicts=verdicts,
        ),
        make_result(
            optimized,
            verdicts=verdicts,
        ),
    )

    assert status(
        result,
        "low_faithfulness",
    ) == "no_detected_failure"

    assert status(
        result,
        "unsupported_claim",
    ) == "persistent"

    assert status(
        result,
        "answer_quality_problem",
    ) == "persistent"


@pytest.mark.parametrize(
    "before_valid,after_valid,expected",
    [
        (False, True, "resolved"),
        (False, False, "persistent"),
        (True, False, "newly_introduced"),
        (True, True, "no_detected_failure"),
    ],
)
def test_citation_failure_transitions(
    before_valid,
    after_valid,
    expected,
):

    baseline = make_trace(
        1,
        citation_ids=[
            "doc-1"
            if before_valid
            else "invalid-doc"
        ],
    )

    optimized = make_trace(
        101,
        citation_ids=[
            "doc-1"
            if after_valid
            else "invalid-doc"
        ],
    )

    result = compare(
        baseline,
        optimized,
    )

    assert status(
        result,
        "citation_failure",
    ) == expected


@pytest.mark.parametrize(
    "citations",
    [None, []],
)
def test_missing_citations_indeterminate(
    citations,
):

    baseline = make_trace(
        1,
        citation_ids=["invalid-doc"],
    )

    optimized = make_trace(
        101,
        citation_ids=citations,
    )

    result = compare(
        baseline,
        optimized,
    )

    assert status(
        result,
        "citation_failure",
    ) == "indeterminate"


@pytest.mark.parametrize(
    "verdict,signal",
    [
        (
            "not_enough_information",
            "unsupported_claim",
        ),
        (
            "contradicted",
            "contradicted_claim",
        ),
    ],
)
@pytest.mark.parametrize(
    "before_detected,after_detected,expected",
    [
        (True, False, "resolved"),
        (True, True, "persistent"),
        (False, True, "newly_introduced"),
        (False, False, "no_detected_failure"),
    ],
)
def test_claim_failure_transitions(
    verdict,
    signal,
    before_detected,
    after_detected,
    expected,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            verdicts=[
                verdict
                if before_detected
                else "supported"
            ],
        ),
        make_result(
            optimized,
            verdicts=[
                verdict
                if after_detected
                else "supported"
            ],
        ),
    )

    assert status(
        result,
        signal,
    ) == expected


def test_diagnosis_reclassification_not_resolution():

    baseline = missing_retrieval_trace(1)

    optimized = make_trace(101)

    verdicts = [
        "supported",
        "not_enough_information",
    ]

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=0,
            verdicts=verdicts,
        ),
        make_result(
            optimized,
            verdicts=verdicts,
        ),
    )

    diagnosis = result[
        "diagnosis_transition"
    ]

    assert diagnosis[
        "baseline_failure_type"
    ] == "retrieval_failure"

    assert diagnosis[
        "optimized_failure_type"
    ] == "generation_failure"

    assert diagnosis[
        "classification_changed"
    ] is True

    assert status(
        result,
        "retrieval_failure",
    ) == "resolved"

    assert status(
        result,
        "answer_quality_problem",
    ) == "persistent"


@pytest.mark.parametrize(
    "side",
    ["baseline", "optimized"],
)
def test_unreliable_faithfulness_excluded(
    side,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            verdicts=["contradicted"],
            reliable=side != "baseline",
        ),
        make_result(
            optimized,
            reliable=side != "optimized",
        ),
    )

    for signal in (
        "low_faithfulness",
        "unsupported_claim",
        "contradicted_claim",
        "answer_quality_problem",
    ):

        assert status(
            result,
            signal,
        ) == "indeterminate"


def test_changed_reference_excludes_semantic():

    baseline = make_trace(1)

    optimized = make_trace(
        101,
        reference_answer="Attendance must be 85%.",
    )

    result = compare(
        baseline,
        optimized,
    )

    assert status(
        result,
        "low_semantic_similarity",
    ) == "indeterminate"


def test_changed_relevance_excludes_retrieval():

    baseline = make_trace(1)

    optimized = make_trace(
        101,
        relevant_context_ids=["doc-2"],
    )

    result = compare(
        baseline,
        optimized,
    )

    for signal in (
        "retrieval_failure",
        "retrieval_ranking_issue",
        "missing_relevant_contexts",
    ):

        assert status(
            result,
            signal,
        ) == "indeterminate"


def test_changed_context_content_excludes_retrieval():

    baseline = make_trace(1)

    optimized = make_trace(
        101,
        retrieved_contexts=[
            {
                "id": "doc-1",
                "text": "Attendance must be 85%.",
            }
        ],
    )

    result = compare(
        baseline,
        optimized,
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "indeterminate"


def test_changed_top_k_excludes_retrieval():

    result = compare(
        optimized_config=make_config(k=5)
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "indeterminate"

    assert status(
        result,
        "retrieval_ranking_issue",
    ) == "indeterminate"

    assert status(
        result,
        "citation_failure",
    ) == "no_detected_failure"


def test_changed_semantic_evaluator():

    result = compare(
        optimized_config=make_config(
            semantic_evaluator_id="embedding-v2"
        )
    )

    assert status(
        result,
        "low_semantic_similarity",
    ) == "indeterminate"


def test_changed_faithfulness_evaluator():

    result = compare(
        optimized_config=make_config(
            faithfulness_evaluator_id="judge-v2"
        )
    )

    assert status(
        result,
        "low_faithfulness",
    ) == "indeterminate"

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"


def test_missing_semantic_score():

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            semantic=0.4,
        ),
        make_result(
            optimized,
            semantic=None,
        ),
    )

    assert status(
        result,
        "low_semantic_similarity",
    ) == "indeterminate"

    assert status(
        result,
        "answer_quality_problem",
    ) == "indeterminate"


def test_missing_diagnosis():

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = make_result(
        baseline,
        verdicts=[
            "not_enough_information"
        ],
    )

    after = make_result(optimized)

    after.pop("diagnosis")

    result = compare(
        baseline,
        optimized,
        before,
        after,
    )

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"

    assert status(
        result,
        "retrieval_failure",
    ) == "indeterminate"

    assert status(
        result,
        "missing_relevant_contexts",
    ) == "indeterminate"

    assert status(
        result,
        "retrieval_ranking_issue",
    ) == "no_detected_failure"


@pytest.mark.parametrize(
    "findings",
    [
        None,
        {},
        "invalid",
        [None],
        [{}],
        [{"code": 1}],
    ],
)
def test_invalid_diagnosis_findings(
    findings,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    after = make_result(optimized)

    after["diagnosis"]["findings"] = findings

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    assert status(
        result,
        "missing_relevant_contexts",
    ) == "indeterminate"

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"


@pytest.mark.parametrize(
    "field,value",
    [
        ("total_claims", 2),
        ("total_claims", True),
        ("total_claims", None),
        ("supported_claims", 0),
        ("supported_claims", True),
        ("contradicted_claims", 1),
        ("unverifiable_claims", 1),
        ("claims", []),
        ("claims", None),
        ("claims", {}),
    ],
)
def test_inconsistent_claim_details(
    field,
    value,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = make_result(
        baseline,
        verdicts=["contradicted"],
    )

    after = make_result(optimized)

    after["faithfulness_details"][
        field
    ] = value

    result = compare(
        baseline,
        optimized,
        before,
        after,
    )

    assert status(
        result,
        "contradicted_claim",
    ) == "indeterminate"

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"


@pytest.mark.parametrize(
    "claim",
    [
        None,
        {},
        {
            "claim": "",
            "verdict": "supported",
        },
        {
            "claim": "Test claim",
            "verdict": "unknown",
        },
    ],
)
def test_invalid_claim_objects(claim):

    baseline = make_trace(1)

    optimized = make_trace(101)

    after = make_result(optimized)

    after["faithfulness_details"][
        "claims"
    ] = [claim]

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"


def test_claim_score_inconsistent():

    baseline = make_trace(1)

    optimized = make_trace(101)

    after = make_result(optimized)

    after["metrics"][
        "faithfulness_score"
    ] = 0.5

    after["faithfulness_reliability"][
        "raw_score"
    ] = 0.5

    after["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.5

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"

    assert status(
        result,
        "contradicted_claim",
    ) == "indeterminate"


def test_claim_finding_count_inconsistent():

    baseline = make_trace(1)

    optimized = make_trace(101)

    after = make_result(
        optimized,
        verdicts=["contradicted"],
    )

    after["diagnosis"]["findings"] = []

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    assert status(
        result,
        "contradicted_claim",
    ) == "indeterminate"


@pytest.mark.parametrize(
    "field,value",
    [
        ("faithfulness_used_for_diagnosis", False),
        ("faithfulness_used_for_diagnosis", None),
        ("requires_evaluator_review", True),
        ("requires_evaluator_review", None),
    ],
)
def test_claim_diagnosis_reliability_flags(
    field,
    value,
):

    baseline = make_trace(1)

    optimized = make_trace(101)

    after = make_result(optimized)

    after["diagnosis"][field] = value

    result = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    assert status(
        result,
        "unsupported_claim",
    ) == "indeterminate"


def test_known_failure_with_unknown_component():

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            semantic=None,
            verdicts=["contradicted"],
        ),
        make_result(
            optimized,
            semantic=None,
            verdicts=["contradicted"],
        ),
    )

    assert status(
        result,
        "low_semantic_similarity",
    ) == "indeterminate"

    assert status(
        result,
        "answer_quality_problem",
    ) == "persistent"


def test_unknown_component_prevents_resolution():

    baseline = make_trace(1)

    optimized = make_trace(101)

    result = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            semantic=None,
            verdicts=["contradicted"],
        ),
        make_result(
            optimized,
            semantic=None,
        ),
    )

    assert status(
        result,
        "contradicted_claim",
    ) == "resolved"

    assert status(
        result,
        "answer_quality_problem",
    ) == "indeterminate"


def test_metric_value_mismatch():

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = make_result(baseline)

    after = make_result(optimized)

    comparison = make_metric_comparison(
        baseline,
        optimized,
        before,
        after,
    )

    after["metrics"]["recall_at_k"] = 0.2

    result = compare_failure_resolution(
        before,
        after,
        comparison,
    )

    assert status(
        result,
        "retrieval_failure",
    ) == "indeterminate"


@pytest.mark.parametrize(
    "side",
    ["baseline", "optimized"],
)
def test_trace_identity_mismatch(side):

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = make_result(baseline)

    after = make_result(optimized)

    comparison = make_metric_comparison(
        baseline,
        optimized,
        before,
        after,
    )

    if side == "baseline":

        before["trace_id"] = 999

    else:

        after["trace_id"] = 999

    with pytest.raises(
        ValueError,
        match="does not match",
    ):

        compare_failure_resolution(
            before,
            after,
            comparison,
        )


def test_invalid_comparison_side():

    with pytest.raises(
        ValueError,
        match="Invalid comparison side",
    ):

        assess_failure_signals(
            {},
            {},
            "invalid",
        )


def test_empty_summary():

    result = summarize_failure_resolution([])

    assert result["matched_pair_count"] == 0

    assert result["signal_count"] == 9

    for item in result["signals"].values():

        assert item["comparison_coverage"] is None

        assert item["resolution_rate"] is None

        assert item["new_failure_rate"] is None

        assert item["net_failure_change"] is None


def test_summary_resolution_rate():

    baseline = missing_retrieval_trace(1)

    optimized = make_trace(101)

    resolved = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            recall=0,
        ),
        make_result(optimized),
    )

    baseline2 = missing_retrieval_trace(2)

    optimized2 = missing_retrieval_trace(102)

    persistent = compare(
        baseline2,
        optimized2,
        make_result(
            baseline2,
            recall=0,
        ),
        make_result(
            optimized2,
            recall=0,
        ),
    )

    summary = summarize_failure_resolution(
        [resolved, persistent]
    )

    item = summary["signals"][
        "retrieval_failure"
    ]

    assert item["resolved_count"] == 1

    assert item["persistent_count"] == 1

    assert item["resolution_rate"] == 0.5

    assert item["net_failure_change"] == -1


def test_summary_new_failure_rate():

    baseline = make_trace(1)

    optimized = make_trace(
        101,
        citation_ids=["invalid-doc"],
    )

    new_failure = compare(
        baseline,
        optimized,
    )

    healthy = compare(
        make_trace(2),
        make_trace(102),
    )

    summary = summarize_failure_resolution(
        [new_failure, healthy]
    )

    item = summary["signals"][
        "citation_failure"
    ]

    assert item["newly_introduced_count"] == 1

    assert item["new_failure_rate"] == 0.5

    assert item["net_failure_change"] == 1


def test_summary_indeterminate_exclusion():

    baseline = make_trace(1)

    optimized = make_trace(101)

    resolved = compare(
        baseline,
        optimized,
        make_result(
            baseline,
            verdicts=["contradicted"],
        ),
        make_result(optimized),
    )

    baseline2 = make_trace(2)

    optimized2 = make_trace(102)

    unknown = compare(
        baseline2,
        optimized2,
        make_result(
            baseline2,
            verdicts=["contradicted"],
        ),
        make_result(
            optimized2,
            reliable=False,
        ),
    )

    summary = summarize_failure_resolution(
        [resolved, unknown]
    )

    item = summary["signals"][
        "contradicted_claim"
    ]

    assert item["resolved_count"] == 1

    assert item["indeterminate_count"] == 1

    assert item["comparable_pair_count"] == 1

    assert item["comparison_coverage"] == 0.5

    assert item["resolution_rate"] == 1.0


def test_summary_corrected_coverage_regression():

    pairs = [
        compare(
            make_trace(index),
            make_trace(index + 100),
        )
        for index in range(1, 9)
    ]

    changed_relevance = compare(
        make_trace(9),
        make_trace(
            109,
            relevant_context_ids=["doc-2"],
        ),
    )

    baseline = make_trace(10)

    optimized = make_trace(110)

    after = make_result(optimized)

    after.pop("diagnosis")

    missing_diagnosis = compare(
        baseline,
        optimized,
        make_result(baseline),
        after,
    )

    pairs.extend(
        [
            changed_relevance,
            missing_diagnosis,
        ]
    )

    summary = summarize_failure_resolution(
        pairs
    )

    item = summary["signals"][
        "retrieval_failure"
    ]

    assert item["total_pair_count"] == 10

    assert item["comparable_pair_count"] == 8

    assert item["indeterminate_count"] == 2

    assert item["comparison_coverage"] == 0.8


def test_summary_all_indeterminate():

    result = compare(
        optimized_config=make_config(
            metric_implementation_id=None
        )
    )

    summary = summarize_failure_resolution(
        [result]
    )

    for item in summary["signals"].values():

        assert item["comparable_pair_count"] == 0

        assert item["indeterminate_count"] == 1

        assert item["comparison_coverage"] == 0

        assert item["resolution_rate"] is None

        assert item["new_failure_rate"] is None

        assert item["net_failure_change"] is None


def test_pair_transition_accounting():

    result = compare()

    assert (
        result["resolved_count"]
        + result["persistent_count"]
        + result["newly_introduced_count"]
        + result["no_detected_failure_count"]
        + result["indeterminate_count"]
    ) == len(FAILURE_SIGNALS)

    assert set(
        result["transitions"]
    ) == set(FAILURE_SIGNALS)


def test_all_transition_statuses_valid():

    result = compare()

    for item in result["transitions"].values():

        assert item["status"] in RESOLUTION_STATUSES


def test_summary_transition_accounting():

    pairs = [
        compare(
            make_trace(index),
            make_trace(index + 100),
        )
        for index in range(1, 4)
    ]

    summary = summarize_failure_resolution(
        pairs
    )

    for item in summary["signals"].values():

        assert (
            item["resolved_count"]
            + item["persistent_count"]
            + item["newly_introduced_count"]
            + item["no_detected_failure_count"]
            + item["indeterminate_count"]
        ) == len(pairs)

        assert (
            item["comparable_pair_count"]
            + item["indeterminate_count"]
        ) == len(pairs)


def test_comparison_does_not_modify_inputs():

    baseline = make_trace(1)

    optimized = make_trace(101)

    before = make_result(
        baseline,
        verdicts=["contradicted"],
    )

    after = make_result(optimized)

    comparison = make_metric_comparison(
        baseline,
        optimized,
        before,
        after,
    )

    original_before = deepcopy(before)

    original_after = deepcopy(after)

    original_comparison = deepcopy(
        comparison
    )

    compare_failure_resolution(
        before,
        after,
        comparison,
    )

    assert before == original_before

    assert after == original_after

    assert comparison == original_comparison


def test_repeatable_failure_comparison():

    assert compare() == compare()


def test_repeatable_failure_summary():

    pairs = [compare()]

    assert (
        summarize_failure_resolution(pairs)
        == summarize_failure_resolution(pairs)
    )
