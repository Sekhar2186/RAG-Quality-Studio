
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.services.optimization_service import (
    compare_live_runs,
)


def make_run(run_id, k, dataset_id=1):
    return SimpleNamespace(
        id=run_id,
        dataset_id=dataset_id,
        project_id=1,
        model="qwen2.5:1.5b",
        k=k,
        example_count=3,
        created_at=datetime.now(timezone.utc),
        summary={
            "precision_at_k": 0.3333,
            "recall_at_k": 1.0,
            "reciprocal_rank": 1.0,
            "exact_match": 0.0,
            "citation_validity": 1.0,
            "semantic_similarity": 0.8467,
            "faithfulness_score": 1.0,
        },
    )


class FakeScalars:
    def __init__(self, runs):
        self.runs = runs

    def all(self):
        return self.runs


class FakeSession:
    def __init__(self, runs):
        self.runs = runs

    def scalars(self, statement):
        return FakeScalars(self.runs)


@pytest.fixture
def client():
    runs = [
        make_run(1, 1),
        make_run(2, 3),
        make_run(3, 5),
    ]

    def override_db():
        yield FakeSession(runs)

    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_compare_endpoint(client):
    response = client.get(
        "/api/optimization/compare",
        params={"dataset_id": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["dataset_id"] == 1
    assert data["run_count"] == 3
    assert len(data["runs"]) == 3
    assert data["recommendation"] is not None


def test_top_k_summary_endpoint(client):
    response = client.get(
        "/api/optimization/top-k-summary",
        params={"dataset_id": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_runs"] == 3

    configurations = data["configurations"]

    assert len(configurations) == 3
    assert [item["k"] for item in configurations] == [
        1,
        3,
        5,
    ]


def test_invalid_dataset_id(client):
    response = client.get(
        "/api/optimization/compare",
        params={"dataset_id": 0},
    )

    assert response.status_code == 422


def test_duplicate_run_ids(client):
    response = client.get(
        "/api/optimization/compare",
        params=[
            ("dataset_id", "1"),
            ("run_ids", "1"),
            ("run_ids", "1"),
        ],
    )

    assert response.status_code == 422


def test_compare_service_rejects_mixed_datasets():
    runs = [
        make_run(1, 1, dataset_id=1),
        make_run(2, 3, dataset_id=2),
    ]

    with pytest.raises(ValueError):
        compare_live_runs(runs)
