
from pydantic import ValidationError
import pytest

from app.schemas.relevance import (
    RelevanceLabelRequest,
)
from app.services.evaluation_service import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_relevance_label_schema():
    payload = RelevanceLabelRequest(
        relevant_chunk_ids=["chunk_10"],
        reviewed_chunk_ids=[
            "chunk_10",
            "chunk_11",
            "chunk_12",
        ],
    )

    assert payload.relevant_chunk_ids == [
        "chunk_10"
    ]
    assert len(payload.reviewed_chunk_ids) == 3


def test_reviewed_chunks_required():
    with pytest.raises(ValidationError):
        RelevanceLabelRequest(
            relevant_chunk_ids=["chunk_10"],
            reviewed_chunk_ids=[],
        )


def test_retrieval_metrics_with_real_chunk_ids():
    retrieved = [
        "chunk_12",
        "chunk_10",
        "chunk_11",
    ]

    relevant = [
        "chunk_10",
        "chunk_11",
    ]

    assert precision_at_k(
        retrieved,
        relevant,
        3,
    ) == pytest.approx(2 / 3)

    assert recall_at_k(
        retrieved,
        relevant,
        3,
    ) == 1.0

    assert reciprocal_rank(
        retrieved,
        relevant,
        3,
    ) == 0.5


def test_retrieval_failure():
    retrieved = [
        "chunk_20",
        "chunk_21",
    ]

    relevant = [
        "chunk_10",
    ]

    assert precision_at_k(
        retrieved,
        relevant,
        2,
    ) == 0.0

    assert recall_at_k(
        retrieved,
        relevant,
        2,
    ) == 0.0

    assert reciprocal_rank(
        retrieved,
        relevant,
        2,
    ) == 0.0
