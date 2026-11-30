
import json

import httpx
import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app

from app.db.database import Base, get_db

from app.models.dataset import EvaluationExample
from app.models.external_execution import ExternalExecution
from app.models.assessment_report import AssessmentReport

from app.services.assessment_snapshot_service import (
    verify_report_integrity,
)

from app.services import external_execution_service
from app.services import external_assessment_service


@pytest.fixture
def workspace(monkeypatch):

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        "http://127.0.0.1:9000/ask",
    )

    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False
        },
        poolclass=StaticPool,
    )

    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    Base.metadata.create_all(engine)

    def override_get_db():

        db = SessionLocal()

        try:

            yield db

        finally:

            db.close()

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as client:

            yield client, SessionLocal

    finally:

        app.dependency_overrides.pop(
            get_db,
            None,
        )

        Base.metadata.drop_all(engine)

        engine.dispose()


def setup_benchmark(
    workspace,
    count=3,
    empty_relevance=False,
):

    client, SessionLocal = workspace

    response = client.post(
        "/api/projects/",
        json={
            "name": "Assessment Test Project"
        },
    )

    assert response.status_code == 201

    project_id = response.json()["id"]

    response = client.post(
        "/api/external-connections/",
        json={
            "project_id": project_id,
            "name": "Test RAG",
            "endpoint_url": (
                "http://127.0.0.1:9000/ask"
            ),
        },
    )

    assert response.status_code == 201

    connection_id = response.json()["id"]

    response = client.post(
        "/api/datasets/",
        json={
            "project_id": project_id,
            "name": "Assessment Benchmark",
        },
    )

    assert response.status_code == 201

    dataset_id = response.json()["id"]

    with SessionLocal() as db:

        for index in range(1, count + 1):

            db.add(
                EvaluationExample(
                    dataset_id=dataset_id,
                    question=f"Question {index}",
                    reference_answer=f"Answer {index}",
                    generated_answer="Old answer",
                    retrieved_contexts=[],
                    relevant_context_ids=(
                        []
                        if empty_relevance
                        else [f"doc-{index}"]
                    ),
                    citation_ids=[],
                )
            )

        db.commit()

    return {
        "project_id": project_id,
        "connection_id": connection_id,
        "dataset_id": dataset_id,
    }


def assessment_payload(
    benchmark,
    **overrides,
):

    payload = {
        "connection_id": benchmark["connection_id"],
        "dataset_id": benchmark["dataset_id"],
        "source_name": "Automatic Assessment",
        "max_questions": 10,
        "evaluation": {
            "k": 3,
            "include_semantic": False,
            "include_faithfulness": False,
            "include_diagnosis": True,
            "include_advice": True,
        },
    }

    payload.update(overrides)

    return payload


def install_transport(
    monkeypatch,
    handler,
):

    original = (
        external_execution_service
        .execute_external_question
    )

    def wrapped(**kwargs):

        return original(
            **kwargs,
            transport=httpx.MockTransport(
                handler
            ),
        )

    monkeypatch.setattr(
        external_execution_service,
        "execute_external_question",
        wrapped,
    )


def success_handler(request):

    payload = json.loads(request.content)

    index = payload["question"].split()[-1]

    return httpx.Response(
        200,
        json={
            "answer": f"Answer {index}",
            "retrieved_contexts": [
                {
                    "id": f"doc-{index}",
                    "text": f"Answer {index}",
                }
            ],
            "citation_ids": [
                f"doc-{index}"
            ],
        },
    )


def start_assessment(
    workspace,
    monkeypatch,
    handler=success_handler,
    count=3,
    **overrides,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        count=count,
    )

    install_transport(
        monkeypatch,
        handler,
    )

    response = client.post(
        "/api/external-assessments/",
        json=assessment_payload(
            benchmark,
            **overrides,
        ),
    )

    assert response.status_code == 201, (
        response.text
    )

    return response.json()


def count_reports(workspace):

    _, SessionLocal = workspace

    with SessionLocal() as db:

        return db.scalar(
            select(func.count())
            .select_from(AssessmentReport)
        )


def test_complete_assessment(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    assert data["assessment_status"] == "completed"

    assert data["execution_status"] == "completed"

    assert data["persistence_status"] == "completed"

    assert data["evaluation_status"] == "completed"

    assert data["execution_coverage"] == 1.0

    assert data["successful_count"] == 3

    assert data["failed_count"] == 0

    assert data["external_run_id"] is not None

    assert data["report_id"] is not None

    assert data["evaluation"]["trace_count"] == 3

    assert count_reports(workspace) == 1


def test_assessment_report_integrity(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    _, SessionLocal = workspace

    with SessionLocal() as db:

        report = db.get(
            AssessmentReport,
            data["report_id"],
        )

        assert report is not None

        assert report.report_type == "evaluation"

        assert verify_report_integrity(report)

        assert report.source_run_ids == [
            data["external_run_id"]
        ]


def test_report_provenance(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    _, SessionLocal = workspace

    with SessionLocal() as db:

        report = db.get(
            AssessmentReport,
            data["report_id"],
        )

        metadata = report.payload[
            "assessment_metadata"
        ]

        assert metadata["execution_id"] == (
            data["execution_id"]
        )

        assert metadata["connection_id"] == (
            data["connection_id"]
        )

        assert metadata["dataset_id"] == (
            data["dataset_id"]
        )

        assert metadata["execution_coverage"] == 1.0


def test_ground_truth_not_sent(
    workspace,
    monkeypatch,
):

    requests = []

    def handler(request):

        requests.append(
            json.loads(request.content)
        )

        return success_handler(request)

    start_assessment(
        workspace,
        monkeypatch,
        handler=handler,
    )

    assert len(requests) == 3

    assert all(
        set(payload) == {"question"}
        for payload in requests
    )


def test_partial_benchmark_blocked(
    workspace,
    monkeypatch,
):

    def handler(request):

        payload = json.loads(request.content)

        if payload["question"] == "Question 2":

            return httpx.Response(500)

        return success_handler(request)

    data = start_assessment(
        workspace,
        monkeypatch,
        handler=handler,
    )

    assert data["assessment_status"] == "blocked"

    assert data["execution_status"] == (
        "partially_completed"
    )

    assert data["successful_count"] == 2

    assert data["failed_count"] == 1

    assert data["evaluation_status"] == "skipped"

    assert data["report_id"] is None

    assert count_reports(workspace) == 0


def test_failed_benchmark_blocked(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
        handler=lambda request: httpx.Response(503),
    )

    assert data["execution_status"] == "failed"

    assert data["assessment_status"] == "blocked"

    assert data["evaluation_status"] == "skipped"

    assert data["execution_coverage"] == 0.0

    assert data["report_id"] is None


def test_evaluation_failure_preserves_execution(
    workspace,
    monkeypatch,
):

    def fail_evaluation(**kwargs):

        raise RuntimeError(
            "Simulated evaluation failure"
        )

    monkeypatch.setattr(
        external_assessment_service,
        "evaluate_external_run",
        fail_evaluation,
    )

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    assert data["assessment_status"] == "failed"

    assert data["execution_status"] == "completed"

    assert data["persistence_status"] == "completed"

    assert data["evaluation_status"] == "failed"

    assert data["external_run_id"] is not None

    assert data["report_id"] is None

    assert count_reports(workspace) == 0


def test_evaluation_recovery_without_http(
    workspace,
    monkeypatch,
):

    requests = []

    def handler(request):

        requests.append(request)

        return success_handler(request)

    original_evaluator = (
        external_assessment_service
        .evaluate_external_run
    )

    def fail_evaluation(**kwargs):

        raise RuntimeError(
            "Simulated failure"
        )

    monkeypatch.setattr(
        external_assessment_service,
        "evaluate_external_run",
        fail_evaluation,
    )

    data = start_assessment(
        workspace,
        monkeypatch,
        handler=handler,
    )

    assert data["evaluation_status"] == "failed"

    assert len(requests) == 3

    monkeypatch.setattr(
        external_assessment_service,
        "evaluate_external_run",
        original_evaluator,
    )

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/"
        f"{data['execution_id']}/evaluate",
        json={},
    )

    assert response.status_code == 200

    recovered = response.json()

    assert recovered["assessment_status"] == (
        "completed"
    )

    assert recovered["external_run_id"] == (
        data["external_run_id"]
    )

    assert recovered["report_id"] is not None

    assert len(requests) == 3


def test_trace_persistence_recovery(
    workspace,
    monkeypatch,
):

    original_persistence = (
        external_execution_service
        .persist_execution_traces
    )

    requests = []

    def handler(request):

        requests.append(request)

        return success_handler(request)

    def fail_persistence(**kwargs):

        raise RuntimeError(
            "Simulated persistence failure"
        )

    monkeypatch.setattr(
        external_execution_service,
        "persist_execution_traces",
        fail_persistence,
    )

    data = start_assessment(
        workspace,
        monkeypatch,
        handler=handler,
    )

    assert data["execution_status"] == "completed"

    assert data["persistence_status"] == "failed"

    assert data["evaluation_status"] == "skipped"

    assert data["external_run_id"] is None

    monkeypatch.setattr(
        external_execution_service,
        "persist_execution_traces",
        original_persistence,
    )

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/"
        f"{data['execution_id']}/evaluate",
        json={},
    )

    assert response.status_code == 200

    recovered = response.json()

    assert recovered["assessment_status"] == (
        "completed"
    )

    assert recovered["external_run_id"] is not None

    assert recovered["report_id"] is not None

    assert len(requests) == 3


def test_recovery_blocks_incomplete_execution(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
        handler=lambda request: httpx.Response(500),
    )

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/"
        f"{data['execution_id']}/evaluate",
        json={},
    )

    assert response.status_code == 200

    assert response.json()["assessment_status"] == (
        "blocked"
    )

    assert count_reports(workspace) == 0


def test_missing_execution(workspace):

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/999999/evaluate",
        json={},
    )

    assert response.status_code == 404


def test_invalid_connection(workspace):

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/",
        json={
            "connection_id": 999999,
            "dataset_id": 1,
            "source_name": "Invalid",
        },
    )

    assert response.status_code == 404


def test_invalid_evaluation_options(
    workspace,
):

    client, SessionLocal = workspace

    benchmark = setup_benchmark(workspace)

    response = client.post(
        "/api/external-assessments/",
        json=assessment_payload(
            benchmark,
            evaluation={"k": 0},
        ),
    )

    assert response.status_code == 422

    with SessionLocal() as db:

        count = db.scalar(
            select(func.count())
            .select_from(ExternalExecution)
        )

        assert count == 0


@pytest.mark.parametrize(
    "diagnosis,advice",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_assessment_feature_flags(
    workspace,
    monkeypatch,
    diagnosis,
    advice,
):

    data = start_assessment(
        workspace,
        monkeypatch,
        evaluation={
            "include_diagnosis": diagnosis,
            "include_advice": advice,
        },
    )

    assert data["assessment_status"] == "completed"

    evaluation = data["evaluation"]

    assert (
        "diagnosis_summary" in evaluation
    ) == diagnosis

    assert (
        "run_improvement_plan" in evaluation
    ) == advice

    for result in evaluation["results"]:

        assert (
            "diagnosis" in result
        ) == diagnosis

        assert (
            "improvement_plan" in result
        ) == advice


def test_repeated_evaluation_creates_new_report(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    client, _ = workspace

    response = client.post(
        "/api/external-assessments/"
        f"{data['execution_id']}/evaluate",
        json={"k": 1},
    )

    assert response.status_code == 200

    second = response.json()

    assert second["assessment_status"] == "completed"

    assert second["external_run_id"] == (
        data["external_run_id"]
    )

    assert second["report_id"] != data["report_id"]

    assert second["evaluation"]["k"] == 1

    assert count_reports(workspace) == 2


def test_relevance_warning(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        empty_relevance=True,
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    response = client.post(
        "/api/external-assessments/",
        json=assessment_payload(benchmark),
    )

    assert response.status_code == 201

    data = response.json()

    assert any(
        "relevance labels" in warning
        for warning in data["warnings"]
    )


def test_assessment_question_limit(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
        count=5,
        max_questions=2,
    )

    assert data["total_count"] == 2

    assert data["successful_count"] == 2

    assert data["evaluation"]["trace_count"] == 2


def test_existing_evaluation_compatibility(
    workspace,
    monkeypatch,
):

    data = start_assessment(
        workspace,
        monkeypatch,
    )

    client, _ = workspace

    response = client.post(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}/evaluate",
        params={
            "k": 3,
            "include_diagnosis": True,
            "include_advice": True,
        },
    )

    assert response.status_code == 200

    manual = response.json()

    automatic = data["evaluation"]

    assert manual["summary"] == (
        automatic["summary"]
    )

    assert manual["faithfulness_summary"] == (
        automatic["faithfulness_summary"]
    )

    assert manual["diagnosis_summary"] == (
        automatic["diagnosis_summary"]
    )

    assert manual["results"] == automatic["results"]
