
import pytest

from app.services.evaluation_service import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    exact_match,
    citation_validity,
    summarize_results,
)


def test_precision_at_k():
    retrieved = ["doc-2", "doc-1", "doc-3"]
    relevant = ["doc-1", "doc-3"]

    result = precision_at_k(retrieved, relevant, 3)

    assert result == pytest.approx(2 / 3)


def test_recall_at_k():
    retrieved = ["doc-2", "doc-1", "doc-3"]
    relevant = ["doc-1", "doc-3"]

    assert recall_at_k(retrieved, relevant, 3) == 1.0


def test_reciprocal_rank():
    retrieved = ["doc-2", "doc-1", "doc-3"]
    relevant = ["doc-1", "doc-3"]

    assert reciprocal_rank(retrieved, relevant, 3) == 0.5


def test_exact_match():
    assert exact_match(
        "The university closes at 8 PM.",
        "University closes at 8 pm",
    ) == 1.0

    assert exact_match(
        "65% attendance",
        "75% attendance",
    ) == 0.0


def test_citation_validity():
    assert citation_validity(
        ["doc-1", "doc-5"],
        ["doc-1", "doc-2"],
    ) == 0.5


def test_missing_ground_truth():
    assert precision_at_k(["doc-1"], [], 3) is None
    assert recall_at_k(["doc-1"], [], 3) is None
    assert reciprocal_rank(["doc-1"], [], 3) is None


def test_missing_citations():
    assert citation_validity([], ["doc-1"]) is None


def test_summary():
    results = [
        {
            "precision_at_k": 1.0,
            "recall_at_k": 1.0,
            "reciprocal_rank": 1.0,
            "exact_match": 1.0,
            "citation_validity": 1.0,
        },
        {
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "reciprocal_rank": 0.0,
            "exact_match": 0.0,
            "citation_validity": None,
        },
    ]

    summary = summarize_results(results)

    assert summary["precision_at_k"] == 0.5
    assert summary["recall_at_k"] == 0.5
    assert summary["reciprocal_rank"] == 0.5
    assert summary["exact_match"] == 0.5
    assert summary["citation_validity"] == 1.0
