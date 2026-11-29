
from types import SimpleNamespace

import pytest

from app.services.external_evaluation_service import (
    evaluate_external_trace,
    summarize_external_results,
)


def make_trace(**overrides):
    data = {
        "question": "What is the attendance requirement?",
        "generated_answer": "75%",
        "reference_answer": "75%",
        "retrieved_contexts": [
            {"id": "doc-1", "text": "Attendance is 75%"},
            {"id": "doc-2", "text": "Library information"},
        ],
        "relevant_context_ids": ["doc-1"],
        "citation_ids": ["doc-1"],
        "generation_time_seconds": 1.5,
    }

    data.update(overrides)

    return SimpleNamespace(**data)


def test_complete_external_trace():
    result = evaluate_external_trace(
        make_trace(),
        k=2,
    )

    assert result["precision_at_k"] == 0.5
    assert result["recall_at_k"] == 1.0
    assert result["reciprocal_rank"] == 1.0
    assert result["exact_match"] == 1.0
    assert result["citation_validity"] == 1.0
    assert result["generation_time_seconds"] == 1.5


def test_missing_evidence():
    result = evaluate_external_trace(
        make_trace(
            reference_answer=None,
            retrieved_contexts=None,
            relevant_context_ids=None,
            citation_ids=None,
            generation_time_seconds=None,
        )
    )

    metric_names = (
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "exact_match",
        "citation_validity",
        "semantic_similarity",
        "faithfulness_score",
        "generation_time_seconds",
    )

    for metric in metric_names:
        assert result[metric] is None

    assert result["faithfulness_details"] is None
    assert result["evaluation_errors"] == []

def test_empty_retrieval_with_known_relevance():
    result = evaluate_external_trace(
        make_trace(
            retrieved_contexts=[],
            relevant_context_ids=["doc-1"],
        )
    )

    assert result["precision_at_k"] == 0.0
    assert result["recall_at_k"] == 0.0
    assert result["reciprocal_rank"] == 0.0


def test_missing_relevance_labels():
    result = evaluate_external_trace(
        make_trace(relevant_context_ids=None)
    )

    assert result["precision_at_k"] is None
    assert result["recall_at_k"] is None
    assert result["reciprocal_rank"] is None


def test_empty_relevance_labels():
    result = evaluate_external_trace(
        make_trace(relevant_context_ids=[])
    )

    assert result["precision_at_k"] is None
    assert result["recall_at_k"] is None
    assert result["reciprocal_rank"] is None


def test_missing_contexts():
    result = evaluate_external_trace(
        make_trace(retrieved_contexts=None)
    )

    assert result["precision_at_k"] is None
    assert result["citation_validity"] is None


def test_invalid_citation():
    result = evaluate_external_trace(
        make_trace(citation_ids=["unknown"])
    )

    assert result["citation_validity"] == 0.0


def test_missing_citations():
    result = evaluate_external_trace(
        make_trace(citation_ids=None)
    )

    assert result["citation_validity"] is None


def test_empty_citations():
    result = evaluate_external_trace(
        make_trace(citation_ids=[])
    )

    assert result["citation_validity"] is None


def test_exact_match_failure():
    result = evaluate_external_trace(
        make_trace(generated_answer="65%")
    )

    assert result["exact_match"] == 0.0


def test_invalid_k():
    with pytest.raises(ValueError):
        evaluate_external_trace(make_trace(), k=0)


def test_summary_excludes_unavailable_metrics():
    complete = evaluate_external_trace(make_trace())

    minimal = evaluate_external_trace(
        make_trace(
            reference_answer=None,
            retrieved_contexts=None,
            relevant_context_ids=None,
            citation_ids=None,
            generation_time_seconds=None,
        )
    )

    summary = summarize_external_results(
        [complete, minimal]
    )

    assert summary["exact_match"]["mean"] == 1.0
    assert summary["exact_match"]["evaluated_count"] == 1
    assert summary["exact_match"]["total_count"] == 2

    assert summary["generation_time_seconds"]["mean"] == 1.5
    assert summary["generation_time_seconds"]["evaluated_count"] == 1


def test_summary_with_no_results():
    summary = summarize_external_results([])

    for metric in summary.values():
        assert metric["mean"] is None
        assert metric["evaluated_count"] == 0
        assert metric["total_count"] == 0


def test_semantic_disabled_by_default(monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Semantic model should not run")

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fail_if_called,
    )

    result = service.evaluate_external_trace(
        make_trace()
    )

    assert result["semantic_similarity"] is None


def test_semantic_enabled(monkeypatch):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda generated, reference: 0.92,
    )

    result = service.evaluate_external_trace(
        make_trace(),
        include_semantic=True,
    )

    assert result["semantic_similarity"] == 0.92
    assert result["exact_match"] == 1.0


def test_semantic_missing_reference(monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Semantic model should not run")

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fail_if_called,
    )

    result = service.evaluate_external_trace(
        make_trace(reference_answer=None),
        include_semantic=True,
    )

    assert result["semantic_similarity"] is None


def test_semantic_empty_generated_answer(monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Semantic model should not run")

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fail_if_called,
    )

    result = service.evaluate_external_trace(
        make_trace(generated_answer=" "),
        include_semantic=True,
    )

    assert result["semantic_similarity"] is None


def test_semantic_model_failure_preserves_other_metrics(
    monkeypatch,
):
    from app.services import external_evaluation_service as service

    def failing_model(*args, **kwargs):
        raise RuntimeError("Embedding model unavailable")

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        failing_model,
    )

    result = service.evaluate_external_trace(
        make_trace(),
        include_semantic=True,
    )

    assert result["semantic_similarity"] is None
    assert result["exact_match"] == 1.0
    assert result["citation_validity"] == 1.0


def test_semantic_summary_coverage(monkeypatch):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda generated, reference: 0.85,
    )

    evaluated = service.evaluate_external_trace(
        make_trace(),
        include_semantic=True,
    )

    missing = service.evaluate_external_trace(
        make_trace(reference_answer=None),
        include_semantic=True,
    )

    summary = service.summarize_external_results(
        [evaluated, missing]
    )

    assert summary["semantic_similarity"]["mean"] == 0.85
    assert (
        summary["semantic_similarity"]["evaluated_count"]
        == 1
    )
    assert summary["semantic_similarity"]["total_count"] == 2


def test_faithfulness_disabled_by_default(monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Faithfulness judge should not run")

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        fail_if_called,
    )

    result = service.evaluate_external_trace(
        make_trace()
    )

    assert result["faithfulness_score"] is None
    assert result["faithfulness_details"] is None


def test_faithfulness_enabled(monkeypatch):
    from app.services import external_evaluation_service as service

    details = {
        "faithfulness_score": 0.5,
        "supported_claims": 1,
        "contradicted_claims": 0,
        "unverifiable_claims": 1,
        "total_claims": 2,
        "claims": [
            {
                "claim": "Attendance is 75%",
                "verdict": "supported",
                "reason": "The evidence confirms 75%",
            },
            {
                "claim": "There is a penalty",
                "verdict": "not_enough_information",
                "reason": "The evidence does not mention penalties",
            },
        ],
    }

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        lambda **kwargs: details,
    )

    result = service.evaluate_external_trace(
        make_trace(),
        include_faithfulness=True,
    )

    assert result["faithfulness_score"] == 0.5
    assert result["faithfulness_details"] == details
    assert result["evaluation_errors"] == []


def test_faithfulness_missing_contexts(monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Judge should not run")

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        fail_if_called,
    )

    result = service.evaluate_external_trace(
        make_trace(retrieved_contexts=None),
        include_faithfulness=True,
    )

    assert result["faithfulness_score"] is None
    assert result["faithfulness_details"] is None
    assert result["evaluation_errors"][0]["metric"] == (
        "faithfulness_score"
    )


def test_faithfulness_empty_contexts():
    result = evaluate_external_trace(
        make_trace(retrieved_contexts=[]),
        include_faithfulness=True,
    )

    assert result["faithfulness_score"] is None
    assert result["evaluation_errors"][0]["reason"] == (
        "Retrieved evidence is unavailable"
    )


def test_faithfulness_empty_answer():
    result = evaluate_external_trace(
        make_trace(generated_answer=" "),
        include_faithfulness=True,
    )

    assert result["faithfulness_score"] is None
    assert result["evaluation_errors"][0]["reason"] == (
        "Generated answer is empty"
    )


def test_faithfulness_judge_failure(monkeypatch):
    from app.services import external_evaluation_service as service
    from app.services.faithfulness_service import FaithfulnessError

    def failing_judge(**kwargs):
        raise FaithfulnessError("Ollama unavailable")

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        failing_judge,
    )

    result = service.evaluate_external_trace(
        make_trace(),
        include_faithfulness=True,
    )

    assert result["faithfulness_score"] is None
    assert result["exact_match"] == 1.0
    assert result["evaluation_errors"][0]["reason"] == (
        "Ollama unavailable"
    )


def test_faithfulness_summary_coverage(monkeypatch):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        lambda **kwargs: {
            "faithfulness_score": 0.75,
            "claims": [],
        },
    )

    evaluated = service.evaluate_external_trace(
        make_trace(),
        include_faithfulness=True,
    )

    missing = service.evaluate_external_trace(
        make_trace(retrieved_contexts=None),
        include_faithfulness=True,
    )

    summary = service.summarize_external_results(
        [evaluated, missing]
    )

    assert summary["faithfulness_score"]["mean"] == 0.75
    assert (
        summary["faithfulness_score"]["evaluated_count"]
        == 1
    )
    assert summary["faithfulness_score"]["total_count"] == 2
