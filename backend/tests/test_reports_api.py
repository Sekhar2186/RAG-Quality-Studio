import json

import pytest
from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app

from app.models.assessment_report import AssessmentReport


@pytest.fixture
def environment():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, engine

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def saved_evaluation(environment):
    client, engine = environment

    project = client.post(
        "/api/projects/",
        json={"name": "Reports Test"},
    )

    assert project.status_code == 201

    project_id = project.json()["id"]

    imported = client.post(
        "/api/external-rag/runs/import",
        params={"project_id": project_id},
        files={
            "file": (
                "test.json",
                json.dumps({
                    "source_name": "Reports Test RAG",
                    "traces": [
                        {
                            "question": "What is RAG?",
                            "generated_answer": "Retrieval AI",
                            "reference_answer": "Retrieval AI",
                        }
                    ],
                }),
                "application/json",
            )
        },
    )

    assert imported.status_code == 201

    run_id = imported.json()["id"]

    evaluated = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate"
    )

    assert evaluated.status_code == 200

    return {
        "client": client,
        "engine": engine,
        "project_id": project_id,
        "run_id": run_id,
        "evaluation": evaluated.json(),
        "report_id": evaluated.json()["report_id"],
    }


def test_empty_reports(environment):
    client, _ = environment

    response = client.get("/api/reports/")

    assert response.status_code == 200
    assert response.json() == []


def test_automatic_evaluation_persistence(
    saved_evaluation,
):
    data = saved_evaluation
    client = data["client"]

    response = client.get(
        f"/api/reports/{data['report_id']}"
    )

    assert response.status_code == 200

    expected = dict(data["evaluation"])
    expected.pop("report_id")

    assert response.json()["payload"] == expected
    assert response.json()["integrity_verified"] is True


def test_list_reports(saved_evaluation):
    client = saved_evaluation["client"]

    response = client.get("/api/reports/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert "payload" not in response.json()[0]


def test_project_filter(saved_evaluation):
    data = saved_evaluation

    response = data["client"].get(
        "/api/reports/",
        params={
            "project_id": data["project_id"],
        },
    )

    assert len(response.json()) == 1


def test_nonmatching_project_filter(
    saved_evaluation,
):
    response = saved_evaluation["client"].get(
        "/api/reports/",
        params={"project_id": 999999},
    )

    assert response.json() == []


def test_report_type_filter(saved_evaluation):
    client = saved_evaluation["client"]

    response = client.get(
        "/api/reports/",
        params={"report_type": "comparison"},
    )

    assert response.json() == []


def test_report_integrity(saved_evaluation):
    data = saved_evaluation

    response = data["client"].get(
        f"/api/reports/{data['report_id']}/verify"
    )

    assert response.status_code == 200
    assert response.json()["integrity_verified"] is True


@pytest.mark.parametrize(
    "format,content_type",
    [
        ("pdf", "application/pdf"),
        ("json", "application/json"),
        ("csv", "text/csv"),
    ],
)
def test_download_formats(
    saved_evaluation,
    format,
    content_type,
):
    data = saved_evaluation

    response = data["client"].get(
        f"/api/reports/{data['report_id']}/download",
        params={"format": format},
    )

    assert response.status_code == 200

    assert response.headers[
        "content-type"
    ].startswith(content_type)

    assert f".{format}" in response.headers[
        "content-disposition"
    ]

    assert response.content


def test_download_does_not_create_report(
    saved_evaluation,
):
    data = saved_evaluation
    client = data["client"]

    client.get(
        f"/api/reports/{data['report_id']}/download"
    )

    assert len(
        client.get("/api/reports/").json()
    ) == 1


def test_delete_report_preserves_source_run(
    saved_evaluation,
):
    data = saved_evaluation
    client = data["client"]

    deleted = client.delete(
        f"/api/reports/{data['report_id']}"
    )

    assert deleted.status_code == 204

    assert client.get(
        f"/api/reports/{data['report_id']}"
    ).status_code == 404

    assert client.get(
        f"/api/external-rag/runs/{data['run_id']}"
    ).status_code == 200


def test_project_deletion_removes_reports(
    saved_evaluation,
):
    data = saved_evaluation
    client = data["client"]

    response = client.delete(
        f"/api/projects/{data['project_id']}"
    )

    assert response.status_code == 204

    assert client.get(
        f"/api/reports/{data['report_id']}"
    ).status_code == 404


def test_missing_report(environment):
    client, _ = environment

    assert client.get(
        "/api/reports/999999"
    ).status_code == 404


def test_invalid_export_format(saved_evaluation):
    data = saved_evaluation

    response = data["client"].get(
        f"/api/reports/{data['report_id']}/download",
        params={"format": "invalid"},
    )

    assert response.status_code == 422


def test_corrupted_report_rejected(
    saved_evaluation,
):
    data = saved_evaluation

    with Session(data["engine"]) as session:
        report = session.get(
            AssessmentReport,
            data["report_id"],
        )

        report.payload = {
            **report.payload,
            "trace_count": 999,
        }

        session.commit()

    response = data["client"].get(
        f"/api/reports/{data['report_id']}/download"
    )

    assert response.status_code == 409

def import_test_run(
    client,
    project_id,
    source_name,
    answer="75 percent",
):
    payload = {
        "source_name": source_name,
        "traces": [
            {
                "question": (
                    "What is the minimum attendance?"
                ),
                "generated_answer": answer,
                "reference_answer": "75 percent",
                "retrieved_contexts": [
                    {
                        "id": "attendance-policy",
                        "text": (
                            "The minimum attendance "
                            "is 75 percent."
                        ),
                    }
                ],
                "citation_ids": [
                    "attendance-policy"
                ],
                "relevant_context_ids": [
                    "attendance-policy"
                ],
                "metadata": {
                    "benchmark_id": "attendance"
                },
            }
        ],
    }

    response = client.post(
        "/api/external-rag/runs/import",
        params={"project_id": project_id},
        files={
            "file": (
                "report-test.json",
                json.dumps(payload),
                "application/json",
            )
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


@pytest.fixture
def assessment_runs(environment):
    client, engine = environment

    project = client.post(
        "/api/projects/",
        json={"name": "Persistence Integration"},
    )

    assert project.status_code == 201

    project_id = project.json()["id"]

    baseline_id = import_test_run(
        client,
        project_id,
        "Baseline RAG",
        answer="60 percent",
    )

    optimized_id = import_test_run(
        client,
        project_id,
        "Optimized RAG",
    )

    return {
        "client": client,
        "engine": engine,
        "project_id": project_id,
        "baseline_id": baseline_id,
        "optimized_id": optimized_id,
    }


def comparison_request(data):
    return {
        "baseline_run_id": data["baseline_id"],
        "optimized_run_id": data["optimized_id"],
        "k": 3,
        "include_semantic": False,
        "include_faithfulness": False,
    }


def readiness_request():
    return {
        "k": 3,
        "include_semantic": False,
        "include_faithfulness": False,
        "policy": {
            "policy_name": "Integration Test Policy",
            "minimum_trace_count": 1,
            "minimum_unique_questions": 1,
            "require_human_review": True,
            "metric_requirements": [
                {
                    "metric": "recall_at_k",
                    "threshold": 1.0,
                    "minimum_coverage": 1.0,
                    "mandatory": True,
                },
                {
                    "metric": "citation_validity",
                    "threshold": 1.0,
                    "minimum_coverage": 1.0,
                    "mandatory": True,
                },
            ],
        },
    }


@pytest.fixture
def saved_comparison(assessment_runs):
    data = assessment_runs

    response = data["client"].post(
        "/api/external-rag/compare",
        json=comparison_request(data),
    )

    assert response.status_code == 200, response.text

    return {
        **data,
        "assessment": response.json(),
        "report_id": response.json()["report_id"],
        "report_type": "comparison",
        "source_run_ids": [
            data["baseline_id"],
            data["optimized_id"],
        ],
    }


@pytest.fixture
def saved_readiness(assessment_runs):
    data = assessment_runs

    response = data["client"].post(
        f"/api/external-rag/runs/"
        f"{data['optimized_id']}/readiness",
        json=readiness_request(),
    )

    assert response.status_code == 200, response.text

    return {
        **data,
        "assessment": response.json(),
        "report_id": response.json()["report_id"],
        "report_type": "readiness",
        "source_run_ids": [
            data["optimized_id"],
        ],
    }


@pytest.fixture(
    params=[
        "saved_comparison",
        "saved_readiness",
    ]
)
def saved_assessment(request):
    return request.getfixturevalue(request.param)


def test_assessment_snapshot_exact_payload(
    saved_assessment,
):
    data = saved_assessment

    response = data["client"].get(
        f"/api/reports/{data['report_id']}"
    )

    assert response.status_code == 200

    report = response.json()

    expected = dict(data["assessment"])
    expected.pop("report_id")

    assert report["payload"] == expected

    assert report["report_type"] == data["report_type"]

    assert report["project_id"] == data["project_id"]

    assert report["source_run_ids"] == data[
        "source_run_ids"
    ]

    assert report["integrity_verified"] is True


def test_assessment_persisted_in_database(
    saved_assessment,
):
    data = saved_assessment

    with Session(data["engine"]) as session:
        report = session.get(
            AssessmentReport,
            data["report_id"],
        )

        assert report is not None

        assert report.report_type == data[
            "report_type"
        ]

        assert report.project_id == data[
            "project_id"
        ]

        assert report.source_run_ids == data[
            "source_run_ids"
        ]

        assert len(report.payload_hash) == 64

        expected = dict(data["assessment"])
        expected.pop("report_id")

        assert report.payload == expected


@pytest.mark.parametrize(
    "export_format",
    ["pdf", "csv", "json"],
)
def test_assessment_export_formats(
    saved_assessment,
    export_format,
):
    data = saved_assessment

    response = data["client"].get(
        f"/api/reports/{data['report_id']}/download",
        params={"format": export_format},
    )

    assert response.status_code == 200

    assert response.content

    if export_format == "pdf":
        assert response.content.startswith(b"%PDF")

    elif export_format == "json":
        exported = response.json()

        expected = dict(data["assessment"])
        expected.pop("report_id")

        assert exported["assessment"] == expected

        assert exported["integrity_verified"] is True


def test_assessment_exports_do_not_duplicate_reports(
    saved_assessment,
):
    data = saved_assessment
    client = data["client"]

    before = client.get("/api/reports/").json()

    for export_format in ["pdf", "csv", "json"]:
        response = client.get(
            f"/api/reports/{data['report_id']}/download",
            params={"format": export_format},
        )

        assert response.status_code == 200

    after = client.get("/api/reports/").json()

    assert before == after


def test_delete_assessment_preserves_runs(
    saved_assessment,
):
    data = saved_assessment
    client = data["client"]

    response = client.delete(
        f"/api/reports/{data['report_id']}"
    )

    assert response.status_code == 204

    assert client.get(
        f"/api/reports/{data['report_id']}"
    ).status_code == 404

    for run_id in data["source_run_ids"]:
        assert client.get(
            f"/api/external-rag/runs/{run_id}"
        ).status_code == 200


def test_missing_readiness_run_creates_no_report(
    environment,
):
    client, _ = environment

    response = client.post(
        "/api/external-rag/runs/999999/readiness",
        json=readiness_request(),
    )

    assert response.status_code == 404

    assert client.get("/api/reports/").json() == []


def test_invalid_readiness_policy_creates_no_report(
    assessment_runs,
):
    data = assessment_runs

    body = readiness_request()

    body["policy"]["minimum_trace_count"] = 0

    response = data["client"].post(
        f"/api/external-rag/runs/"
        f"{data['optimized_id']}/readiness",
        json=body,
    )

    assert response.status_code == 422

    assert data["client"].get(
        "/api/reports/"
    ).json() == []


def test_missing_comparison_run_creates_no_report(
    assessment_runs,
):
    data = assessment_runs

    body = comparison_request(data)
    body["optimized_run_id"] = 999999

    response = data["client"].post(
        "/api/external-rag/compare",
        json=body,
    )

    assert response.status_code == 404

    assert data["client"].get(
        "/api/reports/"
    ).json() == []


def test_same_run_comparison_creates_no_report(
    assessment_runs,
):
    data = assessment_runs

    body = comparison_request(data)

    body["optimized_run_id"] = body[
        "baseline_run_id"
    ]

    response = data["client"].post(
        "/api/external-rag/compare",
        json=body,
    )

    assert response.status_code == 422

    assert data["client"].get(
        "/api/reports/"
    ).json() == []