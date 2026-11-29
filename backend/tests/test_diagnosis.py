
from fastapi.testclient import TestClient

from app.main import app

from app.services.diagnosis_service import (
    diagnose_rag_failure,
)


client = TestClient(app)


def test_retrieval_failure():
    result = diagnose_rag_failure(
        recall_at_k=0.2,
        reciprocal_rank=0.25,
        semantic_similarity=0.9,
        faithfulness_score=0.95,
    )

    assert result["failure_type"] == (
        "retrieval_failure"
    )

    assert result["retrieval_status"] == "poor"


def test_generation_failure():
    result = diagnose_rag_failure(
        recall_at_k=1.0,
        reciprocal_rank=1.0,
        semantic_similarity=0.3,
        faithfulness_score=0.4,
        contradicted_claims=1,
    )

    assert result["failure_type"] == (
        "generation_failure"
    )

    assert result["answer_status"] == "poor"


def test_answer_issue_without_labels():
    result = diagnose_rag_failure(
        recall_at_k=None,
        reciprocal_rank=None,
        semantic_similarity=0.4,
        faithfulness_score=0.3,
    )

    assert result["failure_type"] == (
        "answer_quality_issue"
    )


def test_no_detected_failure():
    result = diagnose_rag_failure(
        recall_at_k=1.0,
        reciprocal_rank=1.0,
        semantic_similarity=0.95,
        faithfulness_score=1.0,
    )

    assert result["failure_type"] == (
        "no_detected_failure"
    )

    assert result["recommendations"] == []


def test_insufficient_evidence():
    result = diagnose_rag_failure(
        recall_at_k=None,
        reciprocal_rank=None,
        semantic_similarity=None,
        faithfulness_score=None,
    )

    assert result["failure_type"] == (
        "insufficient_evidence"
    )


def test_diagnosis_api():
    response = client.post(
        "/api/diagnosis/analyze",
        json={
            "recall_at_k": 1.0,
            "reciprocal_rank": 1.0,
            "semantic_similarity": 0.4,
            "faithfulness_score": 0.3,
            "contradicted_claims": 1,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["failure_type"] == (
        "generation_failure"
    )

    assert data["answer_status"] == "poor"


def test_invalid_metric_rejected():
    response = client.post(
        "/api/diagnosis/analyze",
        json={
            "recall_at_k": 1.5,
            "semantic_similarity": -0.2,
        },
    )

    assert response.status_code == 422
