
from types import SimpleNamespace

from app.services.external_diagnosis_service import (
    diagnose_external_trace,
    summarize_external_diagnoses,
)


def make_trace(**overrides):
    data = {
        "generated_answer": "Attendance is 75%",
        "reference_answer": "Attendance is 75%",
        "retrieved_contexts": [
            {"id": "doc-1", "text": "Attendance is 75%"}
        ],
        "relevant_context_ids": ["doc-1"],
        "citation_ids": ["doc-1"],
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def make_metrics(**overrides):
    data = {
        "recall_at_k": 1.0,
        "reciprocal_rank": 1.0,
        "semantic_similarity": 1.0,
        "faithfulness_score": 1.0,
        "exact_match": 1.0,
        "faithfulness_details": None,
    }
    data.update(overrides)
    return data


def test_no_findings_with_complete_evidence():
    result = diagnose_external_trace(
        make_trace(), make_metrics()
    )

    assert result["finding_count"] == 0
    assert result["failure_type"] == "no_detected_failure"


def test_missing_relevant_context():
    result = diagnose_external_trace(
        make_trace(
            relevant_context_ids=["doc-1", "doc-2"]
        ),
        make_metrics(recall_at_k=0.5),
    )

    finding = result["findings"][0]

    assert finding["code"] == "missing_relevant_contexts"
    assert finding["evidence"]["missing_context_ids"] == [
        "doc-2"
    ]


def test_invalid_citation():
    result = diagnose_external_trace(
        make_trace(citation_ids=["doc-9"]),
        make_metrics(),
    )

    assert result["findings"][0]["code"] == (
        "invalid_citations"
    )
    assert result["findings"][0]["evidence"][
        "invalid_citation_ids"
    ] == ["doc-9"]


def test_reference_mismatch_is_informational():
    result = diagnose_external_trace(
        make_trace(
            generated_answer="Minimum attendance is 75%"
        ),
        make_metrics(exact_match=0.0),
    )

    finding = result["findings"][0]

    assert finding["code"] == "reference_answer_mismatch"
    assert finding["severity"] == "info"


def test_contradicted_claim():
    result = diagnose_external_trace(
        make_trace(),
        make_metrics(
            faithfulness_score=0.5,
            faithfulness_details={
                "contradicted_claims": 1,
                "unverifiable_claims": 0,
                "claims": [
                    {
                        "claim": "A penalty is mandatory",
                        "verdict": "contradicted",
                        "reason": "Evidence says no penalty",
                    }
                ],
            },
        ),
    )

    assert result["findings"][0]["code"] == (
        "contradicted_claim"
    )
    assert result["findings"][0]["severity"] == "high"


def test_unsupported_claim():
    result = diagnose_external_trace(
        make_trace(),
        make_metrics(
            faithfulness_score=0.5,
            faithfulness_details={
                "contradicted_claims": 0,
                "unverifiable_claims": 1,
                "claims": [
                    {
                        "claim": "There is a penalty",
                        "verdict": "not_enough_information",
                        "reason": "Penalty not mentioned",
                    }
                ],
            },
        ),
    )

    assert result["findings"][0]["code"] == (
        "unsupported_claim"
    )
    assert result["findings"][0]["severity"] == "medium"


def test_missing_evidence_not_treated_as_failure():
    result = diagnose_external_trace(
        make_trace(
            reference_answer=None,
            retrieved_contexts=None,
            relevant_context_ids=None,
            citation_ids=None,
        ),
        make_metrics(
            recall_at_k=None,
            reciprocal_rank=None,
            semantic_similarity=None,
            faithfulness_score=None,
            exact_match=None,
        ),
    )

    assert result["failure_type"] == "insufficient_evidence"
    assert result["finding_count"] == 0


def test_diagnosis_summary():
    first = diagnose_external_trace(
        make_trace(citation_ids=["missing"]),
        make_metrics(),
    )
    second = diagnose_external_trace(
        make_trace(
            generated_answer="Different answer"
        ),
        make_metrics(exact_match=0.0),
    )

    summary = summarize_external_diagnoses(
        [first, second]
    )

    assert summary["trace_count"] == 2
    assert summary["total_findings"] == 2
    assert summary["findings_by_category"]["citation"] == 1
    assert summary["findings_by_category"]["answer"] == 1
