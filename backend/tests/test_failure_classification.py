
from copy import deepcopy

import pytest

from app.services.external_diagnosis_service import (
    classify_external_failures,
    summarize_external_diagnoses,
)

from app.services.unified_advisor_service import (
    separate_evaluation_errors,
    generate_unified_improvement_plan,
)


def make_base(
    retrieval="adequate",
    answer="adequate",
    failure_type="no_detected_failure",
):
    return {
        "failure_type": failure_type,
        "retrieval_status": retrieval,
        "answer_status": answer,
        "explanation": "Test diagnosis",
        "signals": [],
        "recommendations": [],
    }


def make_findings(*codes):
    return [
        {"code": code}
        for code in codes
    ]


def classify(
    retrieval="adequate",
    answer="adequate",
    codes=(),
    citation=1.0,
    failure_type="no_detected_failure",
):
    return classify_external_failures(
        base=make_base(
            retrieval,
            answer,
            failure_type,
        ),
        findings=make_findings(*codes),
        metrics={
            "citation_validity": citation
        },
    )


def make_metrics(**overrides):
    metrics = {
        "recall_at_k": 1.0,
        "reciprocal_rank": 1.0,
        "semantic_similarity": 1.0,
        "faithfulness_score": None,
        "citation_validity": 1.0,
        "faithfulness_details": None,
        "evaluation_errors": [],
        "faithfulness_reliability": {
            "status": "insufficient_evidence",
            "raw_score": None,
            "diagnostic_score": None,
            "usable_for_diagnosis": False,
            "requires_review": False,
        },
    }

    metrics.update(overrides)

    return metrics


def make_diagnosis():
    return {
        "failure_type": "insufficient_evidence",
        "findings": [],
    }


def recommendation_codes(plan):
    return {
        item["finding_code"]
        for item in plan["recommendations"]
    }


def test_citation_failure():
    result = classify(citation=0)

    assert result["failure_type"] == "citation_failure"
    assert result["citation_status"] == "poor"


def test_partial_citation_failure():
    result = classify(citation=0.5)

    assert result["failure_type"] == "citation_failure"


def test_invalid_citation_finding():
    result = classify(
        codes=("invalid_citations",),
        citation=None,
    )

    assert result["failure_type"] == "citation_failure"


def test_valid_citation():
    result = classify()

    assert result["citation_status"] == "adequate"
    assert result["detected_failure_types"] == []


def test_missing_citation_metric():
    result = classify(citation=None)

    assert result["citation_status"] == "unknown"
    assert result["detected_failure_count"] == 0


def test_retrieval_failure():
    result = classify(retrieval="poor")

    assert result["failure_type"] == "retrieval_failure"


def test_missing_relevant_contexts():
    result = classify(
        codes=("missing_relevant_contexts",)
    )

    assert result["failure_type"] == "retrieval_failure"


def test_generation_failure():
    result = classify(answer="poor")

    assert result["failure_type"] == "generation_failure"


def test_unsupported_claim():
    result = classify(
        codes=("unsupported_claim",)
    )

    assert result["failure_type"] == "generation_failure"


def test_contradicted_claim():
    result = classify(
        codes=("contradicted_claim",)
    )

    assert result["failure_type"] == "generation_failure"


def test_reference_mismatch_alone():
    result = classify(
        codes=("reference_answer_mismatch",)
    )

    assert result["detected_failure_count"] == 0


def test_retrieval_and_answer_failure():
    result = classify(
        retrieval="poor",
        answer="poor",
    )

    assert result["failure_type"] == "retrieval_failure"

    assert result["detected_failure_types"] == [
        "retrieval_failure",
        "answer_quality_issue",
    ]


def test_retrieval_and_citation_failure():
    result = classify(
        retrieval="poor",
        citation=0,
    )

    assert result["detected_failure_types"] == [
        "retrieval_failure",
        "citation_failure",
    ]


def test_generation_and_citation_failure():
    result = classify(
        answer="poor",
        citation=0,
    )

    assert result["detected_failure_types"] == [
        "generation_failure",
        "citation_failure",
    ]


def test_three_failure_categories():
    result = classify(
        retrieval="poor",
        answer="poor",
        citation=0,
    )

    assert result["detected_failure_count"] == 3

    assert result["detected_failure_types"] == [
        "retrieval_failure",
        "answer_quality_issue",
        "citation_failure",
    ]


def test_unknown_retrieval_answer_issue():
    result = classify(
        retrieval="unknown",
        answer="poor",
    )

    assert result["failure_type"] == "answer_quality_issue"


def test_insufficient_evidence_preserved():
    result = classify(
        retrieval="unknown",
        answer="unknown",
        citation=None,
        failure_type="insufficient_evidence",
    )

    assert result["failure_type"] == "insufficient_evidence"
    assert result["detected_failure_count"] == 0


def test_classification_does_not_mutate_inputs():
    base = make_base()

    findings = make_findings(
        "invalid_citations"
    )

    metrics = {
        "citation_validity": 0
    }

    original = deepcopy(
        (base, findings, metrics)
    )

    classify_external_failures(
        base,
        findings,
        metrics,
    )

    assert (base, findings, metrics) == original


def test_multi_failure_summary():
    first = classify(
        retrieval="poor",
        answer="poor",
        citation=0,
    )

    second = classify(
        citation=0
    )

    first["findings"] = []
    second["findings"] = []

    summary = summarize_external_diagnoses(
        [first, second]
    )

    assert summary["trace_count"] == 2
    assert summary["multi_failure_trace_count"] == 1

    assert summary["detected_failure_types"] == {
        "retrieval_failure": 1,
        "answer_quality_issue": 1,
        "citation_failure": 2,
    }


def test_empty_diagnosis_summary():
    summary = summarize_external_diagnoses([])

    assert summary["trace_count"] == 0
    assert summary["multi_failure_trace_count"] == 0
    assert summary["detected_failure_types"] == {}


@pytest.mark.parametrize(
    "reason",
    [
        "Generated answer is empty",
        "Retrieved evidence is unavailable",
    ],
)
def test_missing_inputs_separated(reason):
    metrics = {
        "evaluation_errors": [
            {
                "metric": "faithfulness_score",
                "reason": reason,
            }
        ]
    }

    missing, execution = separate_evaluation_errors(
        metrics
    )

    assert len(missing) == 1
    assert execution == []


@pytest.mark.parametrize(
    "metric,reason",
    [
        (
            "faithfulness_score",
            "Ollama unavailable",
        ),
        (
            "semantic_similarity",
            "Embedding evaluation failed",
        ),
        (
            "faithfulness_score",
            "Claim extraction failed",
        ),
    ],
)
def test_execution_errors_separated(metric, reason):
    metrics = {
        "evaluation_errors": [
            {
                "metric": metric,
                "reason": reason,
            }
        ]
    }

    missing, execution = separate_evaluation_errors(
        metrics
    )

    assert missing == []
    assert len(execution) == 1


def test_empty_error_list():
    missing, execution = separate_evaluation_errors({})

    assert missing == []
    assert execution == []


def test_missing_context_advisor():
    metrics = make_metrics(
        evaluation_errors=[
            {
                "metric": "faithfulness_score",
                "reason": "Retrieved evidence is unavailable",
            }
        ]
    )

    plan = generate_unified_improvement_plan(
        make_diagnosis(),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "evaluation_coverage_gap" in codes
    assert "evaluation_execution_error" not in codes
    assert plan["missing_input_count"] == 1
    assert plan["execution_error_count"] == 0
    assert plan["requires_evaluator_review"] is False


def test_empty_answer_advisor():
    metrics = make_metrics(
        evaluation_errors=[
            {
                "metric": "faithfulness_score",
                "reason": "Generated answer is empty",
            }
        ]
    )

    plan = generate_unified_improvement_plan(
        make_diagnosis(),
        metrics,
    )

    assert plan["missing_input_count"] == 1
    assert plan["execution_error_count"] == 0

    assert (
        "evaluation_execution_error"
        not in recommendation_codes(plan)
    )


def test_actual_execution_failure_advisor():
    metrics = make_metrics(
        evaluation_errors=[
            {
                "metric": "semantic_similarity",
                "reason": "Embedding evaluation failed",
            }
        ]
    )

    plan = generate_unified_improvement_plan(
        make_diagnosis(),
        metrics,
    )

    assert plan["execution_error_count"] == 1
    assert plan["missing_input_count"] == 0
    assert plan["requires_evaluator_review"] is True

    assert (
        "evaluation_execution_error"
        in recommendation_codes(plan)
    )


def test_mixed_missing_and_execution_errors():
    metrics = make_metrics(
        evaluation_errors=[
            {
                "metric": "faithfulness_score",
                "reason": "Retrieved evidence is unavailable",
            },
            {
                "metric": "semantic_similarity",
                "reason": "Embedding evaluation failed",
            },
        ]
    )

    plan = generate_unified_improvement_plan(
        make_diagnosis(),
        metrics,
    )

    codes = recommendation_codes(plan)

    assert "evaluation_coverage_gap" in codes
    assert "evaluation_execution_error" in codes

    assert plan["missing_input_count"] == 1
    assert plan["execution_error_count"] == 1
    assert plan["requires_evaluator_review"] is True

    execution = next(
        item
        for item in plan["recommendations"]
        if item["finding_code"]
        == "evaluation_execution_error"
    )

    assert execution["evidence_count"] == 1

    assert execution["evidence"][0]["metric"] == (
        "semantic_similarity"
    )
