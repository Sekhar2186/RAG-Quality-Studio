from copy import deepcopy

import pytest

from pydantic import ValidationError

from app.schemas.readiness import (
    MetricRequirement,
    ReadinessPolicy,
    ReadinessRequest,
)

from app.services.quality_gate_service import (
    evaluate_quality_gate,
    extract_readiness_value,
)

from app.services.deployment_readiness_service import (
    assess_evaluated_results,
)


def make_policy(**kwargs):

    defaults = {
        "minimum_trace_count": 3,
        "minimum_unique_questions": 3,
        "require_human_review": False,
    }

    defaults.update(kwargs)

    return ReadinessPolicy(**defaults)


def make_result(trace_id):

    return {
        "trace_id": trace_id,
        "question": f"Question {trace_id}",
        "metrics": {
            "precision_at_k": 0.8,
            "recall_at_k": 1.0,
            "reciprocal_rank": 1.0,
            "exact_match": 1.0,
            "citation_validity": 1.0,
            "semantic_similarity": 1.0,
            "faithfulness_score": 1.0,
            "generation_time_seconds": 1.0,
        },
        "faithfulness_details": {
            "faithfulness_score": 1.0,
            "total_claims": 1,
            "supported_claims": 1,
            "contradicted_claims": 0,
            "unverifiable_claims": 0,
            "claims": [
                {
                    "claim": "A supported claim.",
                    "verdict": "supported",
                    "reason": "Mock evidence.",
                }
            ],
        },
        "faithfulness_reliability": {
            "status": "provisional",
            "raw_score": 1.0,
            "diagnostic_score": 1.0,
            "usable_for_diagnosis": True,
            "requires_review": False,
        },
        "diagnosis": {
            "failure_type": "no_detected_failure",
            "findings": [],
            "requires_evaluator_review": False,
        },
        "evaluation_errors": [],
    }


@pytest.fixture
def results():

    return [
        make_result(1),
        make_result(2),
        make_result(3),
    ]


def assess(results, **kwargs):

    return assess_evaluated_results(
        results,
        make_policy(**kwargs),
    )


def verdict(results, **kwargs):

    return assess(
        results,
        **kwargs,
    )["verdict"]["readiness_verdict"]


def test_ready(results):

    assert verdict(results) == (
        "ready_under_assessed_policy"
    )


def test_human_review_pending(results):

    assert verdict(
        results,
        require_human_review=True,
    ) == "conditionally_ready"


def test_insufficient_sample_size(results):

    assert verdict(
        results,
        minimum_trace_count=50,
    ) == "insufficient_evidence"


def test_duplicate_questions(results):

    for result in results:
        result["question"] = "Same question"

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_normalized_duplicate_questions(results):

    results[0]["question"] = "What is the fee?"
    results[1]["question"] = " WHAT  IS THE FEE? "

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_empty_results():

    assert verdict([]) == "insufficient_evidence"


@pytest.mark.parametrize(
    "metric,value",
    [
        ("recall_at_k", 0.2),
        ("semantic_similarity", 0.2),
        ("citation_validity", 0.0),
    ],
)
def test_failed_quality_gate(
    results,
    metric,
    value,
):

    for result in results:
        result["metrics"][metric] = value

    assert verdict(results) == "not_ready"


@pytest.mark.parametrize(
    "metric",
    [
        "recall_at_k",
        "semantic_similarity",
        "citation_validity",
        "faithfulness_score",
    ],
)
def test_missing_metric(
    results,
    metric,
):

    for result in results:
        result["metrics"][metric] = None

    assert verdict(results) == (
        "insufficient_evidence"
    )


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        -0.1,
        1.1,
        float("nan"),
        float("inf"),
        "0.9",
    ],
)
def test_invalid_metric_values(value):

    result = make_result(1)

    result["metrics"]["recall_at_k"] = value

    assert extract_readiness_value(
        result,
        "recall_at_k",
    ) is None


def test_unreliable_faithfulness_excluded(results):

    results[0]["faithfulness_reliability"][
        "requires_review"
    ] = True

    assessment = assess(results)

    gate = next(
        gate
        for gate in assessment["quality_gates"]["gates"]
        if gate["metric"] == "faithfulness_score"
    )

    assert gate["evaluated_count"] == 2

    assert gate["status"] == (
        "insufficient_evidence"
    )

    assert assessment["verdict"][
        "readiness_verdict"
    ] == "not_ready"


def test_missing_reliability(results):

    results[0].pop(
        "faithfulness_reliability"
    )

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_inconsistent_faithfulness_score():

    result = make_result(1)

    result["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.5

    assert extract_readiness_value(
        result,
        "faithfulness_score",
    ) is None


def test_invalid_citation_is_critical(results):

    results[0]["metrics"][
        "citation_validity"
    ] = 0.5

    assessment = assess(results)

    risks = assessment["risk_assessment"]

    assert risks[
        "critical_failure_trace_count"
    ] == 1

    assert risks[
        "critical_failure_trace_ids"
    ] == [1]

    assert assessment["verdict"][
        "readiness_verdict"
    ] == "not_ready"


def test_contradicted_claim_is_critical(results):

    result = results[0]

    result["metrics"]["faithfulness_score"] = 0.0

    result["faithfulness_reliability"][
        "raw_score"
    ] = 0.0

    result["faithfulness_reliability"][
        "diagnostic_score"
    ] = 0.0

    details = result["faithfulness_details"]

    details["faithfulness_score"] = 0.0
    details["supported_claims"] = 0
    details["contradicted_claims"] = 1

    details["claims"][0]["verdict"] = (
        "contradicted"
    )

    assessment = assess(results)

    assert assessment["risk_assessment"][
        "critical_failure_counts"
    ]["contradicted_claim"] == 1

    assert assessment["verdict"][
        "readiness_verdict"
    ] == "not_ready"


def test_execution_error(results):

    results[0]["evaluation_errors"] = [
        {
            "metric": "semantic_similarity",
            "reason": "Embedding evaluation failed",
        }
    ]

    assert verdict(results) == "not_ready"


def test_missing_input_not_execution_error(results):

    results[0]["evaluation_errors"] = [
        {
            "metric": "faithfulness_score",
            "reason": "Retrieved evidence is unavailable",
        }
    ]

    assessment = assess(results)

    assert assessment["risk_assessment"][
        "execution_error_trace_count"
    ] == 0


def test_missing_diagnosis(results):

    results[0].pop("diagnosis")

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_missing_claim_evidence(results):

    results[0]["faithfulness_details"] = None

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_inconsistent_claim_counts(results):

    results[0]["faithfulness_details"][
        "contradicted_claims"
    ] = 1

    assert verdict(results) == (
        "insufficient_evidence"
    )


def test_optional_gate_failure(results):

    requirements = [
        MetricRequirement(
            metric="recall_at_k",
            threshold=0.9,
        ),
        MetricRequirement(
            metric="precision_at_k",
            threshold=1.0,
            mandatory=False,
        ),
    ]

    assert verdict(
        results,
        metric_requirements=requirements,
    ) == "conditionally_ready"


def test_latency_gate_passes(results):

    gate = evaluate_quality_gate(
        results,
        MetricRequirement(
            metric="generation_time_seconds",
            threshold=2.0,
        ),
    )

    assert gate["status"] == "passed"


def test_latency_gate_fails(results):

    gate = evaluate_quality_gate(
        results,
        MetricRequirement(
            metric="generation_time_seconds",
            threshold=0.5,
        ),
    )

    assert gate["status"] == "failed"


def test_missing_latency(results):

    for result in results:

        result["metrics"][
            "generation_time_seconds"
        ] = None

    gate = evaluate_quality_gate(
        results,
        MetricRequirement(
            metric="generation_time_seconds",
            threshold=2.0,
        ),
    )

    assert gate["status"] == (
        "insufficient_evidence"
    )


def test_blocker_takes_precedence(results):

    results[0]["metrics"][
        "citation_validity"
    ] = 0.0

    assert verdict(
        results,
        minimum_trace_count=100,
    ) == "not_ready"


def test_no_deployment_authorization(results):

    decision = assess(results)["verdict"]

    assert decision["deployment_authorized"] is False

    assert decision[
        "production_safety_certified"
    ] is False


def test_default_policy_requires_review():

    assert ReadinessPolicy().require_human_review


def test_default_policy_minimum_size():

    assert ReadinessPolicy().minimum_trace_count == 50


def test_duplicate_metric_requirements():

    requirement = MetricRequirement(
        metric="recall_at_k",
        threshold=0.9,
    )

    with pytest.raises(ValidationError):

        ReadinessPolicy(
            metric_requirements=[
                requirement,
                requirement,
            ]
        )


def test_no_mandatory_metrics():

    with pytest.raises(ValidationError):

        ReadinessPolicy(
            metric_requirements=[
                MetricRequirement(
                    metric="recall_at_k",
                    threshold=0.9,
                    mandatory=False,
                )
            ]
        )


@pytest.mark.parametrize(
    "threshold",
    [
        -0.1,
        1.1,
        float("nan"),
        float("inf"),
        True,
        "0.9",
    ],
)
def test_invalid_threshold(threshold):

    with pytest.raises(ValidationError):

        MetricRequirement(
            metric="recall_at_k",
            threshold=threshold,
        )


@pytest.mark.parametrize(
    "coverage",
    [
        -0.1,
        0.0,
        1.1,
        True,
    ],
)
def test_invalid_coverage(coverage):

    with pytest.raises(ValidationError):

        MetricRequirement(
            metric="recall_at_k",
            threshold=0.9,
            minimum_coverage=coverage,
        )


def test_high_stakes_requires_review():

    with pytest.raises(ValidationError):

        ReadinessPolicy(
            risk_profile="high_stakes",
            require_human_review=False,
        )


def test_high_stakes_disallows_critical_failures():

    with pytest.raises(ValidationError):

        ReadinessPolicy(
            risk_profile="high_stakes",
            maximum_critical_failure_rate=0.01,
        )


@pytest.mark.parametrize(
    "k",
    [
        0,
        -1,
        101,
        True,
        "3",
    ],
)
def test_invalid_k(k):

    with pytest.raises(ValidationError):

        ReadinessRequest(k=k)


def test_unknown_policy_field():

    with pytest.raises(ValidationError):

        ReadinessPolicy(
            unknown_field=True,
        )


def test_duplicate_trace_ids(results):

    results[1]["trace_id"] = 1

    with pytest.raises(
        ValueError,
        match="Duplicate evaluated trace ID",
    ):

        assess(results)


@pytest.mark.parametrize(
    "trace_id",
    [
        0,
        -1,
        True,
        "1",
        None,
    ],
)
def test_invalid_trace_id(results, trace_id):

    results[0]["trace_id"] = trace_id

    with pytest.raises(
        ValueError,
        match="Invalid evaluated trace ID",
    ):

        assess(results)


def test_inputs_not_modified(results):

    original = deepcopy(results)

    assess(results)

    assert results == original


def test_missing_scores_not_treated_as_zero(results):

    results[0]["metrics"][
        "recall_at_k"
    ] = None

    gate = evaluate_quality_gate(
        results,
        MetricRequirement(
            metric="recall_at_k",
            threshold=0.9,
        ),
    )

    assert gate["actual_mean"] == 1.0

    assert gate["evaluated_count"] == 2

    assert gate["status"] == (
        "insufficient_evidence"
    )


def test_required_additional_questions(results):

    assessment = assess(
        results,
        minimum_trace_count=50,
        minimum_unique_questions=50,
    )

    evidence = assessment[
        "evidence_sufficiency"
    ]

    assert evidence[
        "additional_traces_required"
    ] == 47

    assert evidence[
        "additional_unique_questions_required"
    ] == 47

from types import SimpleNamespace

from app.services import deployment_readiness_service as readiness_service

from app.services import external_comparison_service as comparison_service


def make_external_run():

    return SimpleNamespace(
        id=5,
        project_id=3,
        source_name="Integration Test RAG",
        traces=[
            SimpleNamespace(id=3),
            SimpleNamespace(id=1),
            SimpleNamespace(id=2),
        ],
    )


def test_readiness_orchestration(monkeypatch):

    run = make_external_run()

    evaluated_ids = []

    def fake_evaluate_trace(
        trace,
        k,
        include_semantic,
        include_faithfulness,
    ):

        evaluated_ids.append(trace.id)

        assert k == 3
        assert include_semantic is True
        assert include_faithfulness is True

        return make_result(trace.id)

    monkeypatch.setattr(
        comparison_service,
        "evaluate_comparison_trace",
        fake_evaluate_trace,
    )

    request = ReadinessRequest(
        policy=make_policy(),
    )

    response = readiness_service.assess_external_run_readiness(
        run,
        request,
    )

    assert evaluated_ids == [1, 2, 3]

    assert response["run_id"] == 5

    assert response["project_id"] == 3

    assert response["trace_count"] == 3

    assert response["verdict"][
        "readiness_verdict"
    ] == "ready_under_assessed_policy"

    assert response["verdict"][
        "deployment_authorized"
    ] is False


def test_empty_run_rejected():

    run = make_external_run()

    run.traces = []

    with pytest.raises(
        ValueError,
        match="Cannot assess an empty external RAG run",
    ):

        readiness_service.assess_external_run_readiness(
            run,
            ReadinessRequest(),
        )


@pytest.mark.parametrize(
    "semantic,faithfulness",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_readiness_configuration_forwarding(
    monkeypatch,
    semantic,
    faithfulness,
):

    run = make_external_run()

    calls = []

    def fake_evaluate_trace(
        trace,
        k,
        include_semantic,
        include_faithfulness,
    ):

        calls.append(
            (
                trace.id,
                k,
                include_semantic,
                include_faithfulness,
            )
        )

        return make_result(trace.id)

    monkeypatch.setattr(
        comparison_service,
        "evaluate_comparison_trace",
        fake_evaluate_trace,
    )

    request = ReadinessRequest(
        k=5,
        include_semantic=semantic,
        include_faithfulness=faithfulness,
        policy=make_policy(),
    )

    response = readiness_service.assess_external_run_readiness(
        run,
        request,
    )

    assert calls == [
        (1, 5, semantic, faithfulness),
        (2, 5, semantic, faithfulness),
        (3, 5, semantic, faithfulness),
    ]

    assert response["configuration"] == {
        "k": 5,
        "include_semantic": semantic,
        "include_faithfulness": faithfulness,
    }