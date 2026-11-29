
import app.main  # Register application ORM models

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import external_rag

from app.db.database import get_db


@pytest.fixture
def comparison_client():

    app = FastAPI()

    app.include_router(
        external_rag.router
    )

    db = Mock()

    def override_db():

        yield db

    app.dependency_overrides[
        get_db
    ] = override_db

    with TestClient(app) as client:

        yield client, db

    app.dependency_overrides.clear()


def make_run(
    run_id,
    project_id=1,
    empty=False,
):

    return SimpleNamespace(
        id=run_id,

        project_id=project_id,

        traces=[] if empty else [object()],
    )


def request_body():

    return {
        "baseline_run_id": 1,

        "optimized_run_id": 2,

        "k": 3,

        "include_semantic": False,

        "include_faithfulness": False,
    }


def test_comparison_endpoint(
    comparison_client,
    monkeypatch,
):

    client, db = comparison_client

    baseline = make_run(1)

    optimized = make_run(2)

    db.scalar.side_effect = [
        baseline,
        optimized,
    ]

    comparison = Mock(
        return_value={
            "baseline_run_id": 1,
            "optimized_run_id": 2,
            "deployment_readiness_assessed": False,
        }
    )

    monkeypatch.setattr(
        external_rag,
        "compare_external_runs",
        comparison,
    )

    snapshot = Mock(return_value=Mock(id=101))

    monkeypatch.setattr(
        external_rag,
        "save_assessment_snapshot",
        snapshot,
    )

    response = client.post(
        "/api/external-rag/compare",
        json=request_body(),
    )

    snapshot.assert_called_once_with(
        db=db,
        report_type="comparison",
        payload=comparison.return_value,
    )

    assert response.status_code == 200
    assert response.json()["report_id"] == 101

    assert response.status_code == 200

    assert response.json()[
        "baseline_run_id"
    ] == 1

    comparison.assert_called_once_with(
        baseline_run=baseline,

        optimized_run=optimized,

        k=3,

        include_semantic=False,

        include_faithfulness=False,
    )


def test_missing_baseline(
    comparison_client,
):

    client, db = comparison_client

    db.scalar.return_value = None

    response = client.post(
        "/api/external-rag/compare",
        json=request_body(),
    )

    assert response.status_code == 404


def test_missing_optimized(
    comparison_client,
):

    client, db = comparison_client

    db.scalar.side_effect = [
        make_run(1),
        None,
    ]

    response = client.post(
        "/api/external-rag/compare",
        json=request_body(),
    )

    assert response.status_code == 404


def test_cross_project(
    comparison_client,
):

    client, db = comparison_client

    db.scalar.side_effect = [
        make_run(1, project_id=1),
        make_run(2, project_id=2),
    ]

    response = client.post(
        "/api/external-rag/compare",
        json=request_body(),
    )

    assert response.status_code == 422


def test_empty_run(
    comparison_client,
):

    client, db = comparison_client

    db.scalar.side_effect = [
        make_run(1, empty=True),
        make_run(2),
    ]

    response = client.post(
        "/api/external-rag/compare",
        json=request_body(),
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"baseline_run_id": 0},
        {"optimized_run_id": -1},
        {"optimized_run_id": 1},
        {"baseline_run_id": True},
        {"baseline_run_id": "1"},
        {"k": 0},
        {"k": 101},
        {"k": True},
        {"unknown_field": True},
    ],
)
def test_invalid_request(
    comparison_client,
    changes,
):

    client, db = comparison_client

    body = request_body()

    body.update(changes)

    response = client.post(
        "/api/external-rag/compare",
        json=body,
    )

    assert response.status_code == 422

    db.scalar.assert_not_called()