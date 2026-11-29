
from types import SimpleNamespace

import pytest

from app.services import live_evaluation_service as service


class FakeVectorService:
    def search(self, project_id, question, top_k):
        return [
            {
                "vector_id": "chunk_10",
                "chunk_id": 10,
                "document_id": 1,
                "chunk_index": 0,
                "text": (
                    "Students must maintain at least "
                    "75% attendance."
                ),
                "similarity": 0.95,
            }
        ]


@pytest.fixture
def fake_dependencies(monkeypatch):
    def fake_generate(prompt):
        return {
            "answer": (
                "Students need 75% attendance "
                "[chunk_10]."
            ),
            "model": "test-model",
        }

    def fake_similarity(
        generated_answer,
        reference_answer,
    ):
        return 0.92

    def fake_faithfulness(
        generated_answer,
        retrieved_contexts,
    ):
        return {
            "faithfulness_score": 1.0,
            "supported_claims": 1,
            "contradicted_claims": 0,
            "unverifiable_claims": 0,
            "total_claims": 1,
            "claims": [
                {
                    "claim": (
                        "Students need 75% attendance."
                    ),
                    "verdict": "supported",
                    "reason": (
                        "The retrieved passage states 75%."
                    ),
                }
            ],
        }

    monkeypatch.setattr(
        service,
        "generate_with_ollama",
        fake_generate,
    )

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fake_similarity,
    )

    monkeypatch.setattr(
        service,
        "evaluate_faithfulness",
        fake_faithfulness,
    )


def make_example():
    return SimpleNamespace(
        id=1,
        question=(
            "What is the minimum attendance requirement?"
        ),
        reference_answer=(
            "Students must maintain 75% attendance."
        ),
    )


def test_advanced_evaluation(fake_dependencies):
    result = service.evaluate_live_question(
        example=make_example(),
        project_id=1,
        k=1,
        vector_service=FakeVectorService(),
        relevant_ids=["chunk_10"],
        advanced_metrics=True,
    )

    assert result["semantic_similarity"] == 0.92
    assert result["faithfulness_score"] == 1.0
    assert result["supported_claims"] == 1

    assert result["diagnosis"]["failure_type"] == (
        "no_detected_failure"
    )


def test_advanced_summary(fake_dependencies):
    result = service.evaluate_live_question(
        example=make_example(),
        project_id=1,
        k=1,
        vector_service=FakeVectorService(),
        relevant_ids=["chunk_10"],
        advanced_metrics=True,
    )

    summary = service.summarize_live_results(
        [result]
    )

    assert summary["semantic_similarity"] == 0.92
    assert summary["faithfulness_score"] == 1.0

    assert summary["diagnosis_counts"][
        "no_detected_failure"
    ] == 1


def test_advanced_metrics_disabled(fake_dependencies):
    result = service.evaluate_live_question(
        example=make_example(),
        project_id=1,
        k=1,
        vector_service=FakeVectorService(),
        relevant_ids=["chunk_10"],
        advanced_metrics=False,
    )

    assert result["semantic_similarity"] is None
    assert result["faithfulness_score"] is None
    assert result["diagnosis"] is None
