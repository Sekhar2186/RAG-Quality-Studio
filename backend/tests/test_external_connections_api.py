
import httpx
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app

from app.models.dataset import EvaluationDataset
from app.models.external_connection import ExternalConnection
from app.models.external_execution import (
    ExternalExecution,
    ExternalExecutionResult,
)
from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)

from app.services.external_http_service import (
    execute_external_question,
)


@pytest.fixture
def workspace(monkeypatch):

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        "http://127.0.0.1:9000/ask",
    )

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, engine

    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def create_project(client):

    response = client.post(
        "/api/projects/",
        json={"name": "External Connection Test"},
    )

    assert response.status_code == 201

    return response.json()["id"]


def connection_payload(project_id, **overrides):

    payload = {
        "project_id": project_id,
        "name": "Local RAG",
        "endpoint_url": "http://127.0.0.1:9000/ask",
        "timeout_seconds": 30,
    }

    payload.update(overrides)

    return payload


def create_connection(client, project_id=None):

    if project_id is None:
        project_id = create_project(client)

    response = client.post(
        "/api/external-connections/",
        json=connection_payload(project_id),
    )

    assert response.status_code == 201

    return response.json()


def connection_url(connection_id):

    return (
        f"/api/external-connections/{connection_id}"
    )


def test_create_connection(workspace):

    client, _ = workspace

    connection = create_connection(client)

    assert connection["name"] == "Local RAG"
    assert connection["http_method"] == "POST"
    assert connection["timeout_seconds"] == 30
    assert connection["request_mapping"] == {
        "question_field": "question"
    }


def test_missing_project(workspace):

    client, _ = workspace

    response = client.post(
        "/api/external-connections/",
        json=connection_payload(999999),
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://example.com/ask",
        "http://localhost:9000/ask",
        "http://127.0.0.1:8000/health",
        "http://127.0.0.1:9000/other",
        "http://127.0.0.1:9000/ask?token=test",
        "http://127.0.0.1:9000/ask#fragment",
        "file:///etc/passwd",
    ],
)
def test_blocked_endpoint(workspace, endpoint):

    client, _ = workspace

    project_id = create_project(client)

    response = client.post(
        "/api/external-connections/",
        json=connection_payload(
            project_id,
            endpoint_url=endpoint,
        ),
    )

    assert response.status_code == 422

    connections = client.get(
        "/api/external-connections/"
    )

    assert connections.json() == []


def test_list_connections(workspace):

    client, _ = workspace

    create_connection(client)
    create_connection(client)

    response = client.get(
        "/api/external-connections/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_filter_connections(workspace):

    client, _ = workspace

    first = create_connection(client)
    create_connection(client)

    response = client.get(
        "/api/external-connections/",
        params={"project_id": first["project_id"]},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == first["id"]


def test_invalid_project_filter(workspace):

    client, _ = workspace

    response = client.get(
        "/api/external-connections/",
        params={"project_id": 0},
    )

    assert response.status_code == 422


def test_get_connection(workspace):

    client, _ = workspace

    connection = create_connection(client)

    response = client.get(
        connection_url(connection["id"])
    )

    assert response.status_code == 200
    assert response.json() == connection


def test_missing_connection(workspace):

    client, _ = workspace

    response = client.get(
        connection_url(999999)
    )

    assert response.status_code == 404


def test_update_connection(workspace):

    client, _ = workspace

    connection = create_connection(client)

    response = client.patch(
        connection_url(connection["id"]),
        json={
            "name": "Updated RAG",
            "timeout_seconds": 60,
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated RAG"
    assert response.json()["timeout_seconds"] == 60
    assert response.json()["project_id"] == (
        connection["project_id"]
    )


def test_update_request_mapping(workspace):

    client, _ = workspace

    connection = create_connection(client)

    response = client.patch(
        connection_url(connection["id"]),
        json={
            "request_mapping": {
                "question_field": "query",
            }
        },
    )

    assert response.status_code == 200
    assert response.json()["request_mapping"] == {
        "question_field": "query"
    }


def test_update_description_to_null(workspace):

    client, _ = workspace

    connection = create_connection(client)

    url = connection_url(connection["id"])

    response = client.patch(
        url,
        json={"description": "Test description"},
    )

    assert response.status_code == 200

    response = client.patch(
        url,
        json={"description": None},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


@pytest.mark.parametrize(
    "updates",
    [
        {"name": None},
        {"name": " "},
        {"endpoint_url": None},
        {"timeout_seconds": 0},
        {"timeout_seconds": 121},
        {"timeout_seconds": None},
        {"request_mapping": None},
        {"response_mapping": None},
        {"project_id": 999},
        {"http_method": "GET"},
        {"endpoint_url": "http://127.0.0.1:8000/health"},
    ],
)
def test_invalid_update_preserves_connection(
    workspace,
    updates,
):

    client, _ = workspace

    connection = create_connection(client)

    url = connection_url(connection["id"])

    response = client.patch(
        url,
        json=updates,
    )

    assert response.status_code == 422

    after = client.get(url).json()

    assert after == connection


def test_delete_unused_connection(workspace):

    client, _ = workspace

    connection = create_connection(client)

    url = connection_url(connection["id"])

    response = client.delete(url)

    assert response.status_code == 204
    assert client.get(url).status_code == 404


def seed_execution(
    engine,
    connection,
    execution_status="completed",
):

    with Session(engine) as db:

        dataset = EvaluationDataset(
            project_id=connection["project_id"],
            name="Benchmark",
        )

        db.add(dataset)
        db.flush()

        run = ExternalRAGRun(
            project_id=connection["project_id"],
            source_name="Live baseline",
            source_type="live_http",
            trace_count=1,
        )

        run.traces.append(
            ExternalRAGTraceRecord(
                question="What is RAG?",
                generated_answer="Retrieval AI",
            )
        )

        db.add(run)
        db.flush()

        execution = ExternalExecution(
            project_id=connection["project_id"],
            connection_id=connection["id"],
            dataset_id=dataset.id,
            external_run_id=run.id,
            status=execution_status,
            total_count=1,
        )

        execution.results.append(
            ExternalExecutionResult(
                example_id=1,
                question="What is RAG?",
                status="success",
            )
        )

        db.add(execution)
        db.commit()


def test_delete_connection_with_history(workspace):

    client, engine = workspace

    connection = create_connection(client)

    seed_execution(engine, connection)

    response = client.delete(
        connection_url(connection["id"])
    )

    assert response.status_code == 409

    assert client.get(
        connection_url(connection["id"])
    ).status_code == 200


def install_mock_transport(
    monkeypatch,
    handler,
):

    from app.api import external_connections as api

    def mocked_execute(**kwargs):

        return execute_external_question(
            **kwargs,
            transport=httpx.MockTransport(handler),
        )

    monkeypatch.setattr(
        api,
        "execute_external_question",
        mocked_execute,
    )


def test_connection_test_success(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    connection = create_connection(client)

    def handler(request):

        assert request.method == "POST"

        return httpx.Response(
            200,
            json={
                "answer": "Attendance is 75%",
                "retrieved_contexts": [
                    {
                        "id": "doc-1",
                        "text": "Attendance is 75%",
                    }
                ],
                "citation_ids": ["doc-1"],
            },
        )

    install_mock_transport(
        monkeypatch,
        handler,
    )

    response = client.post(
        connection_url(connection["id"]) + "/test",
        json={"question": "What is attendance?"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["http_status_code"] == 200
    assert data["request_duration_seconds"] >= 0

    trace = data["trace"]

    assert trace["generated_answer"] == (
        "Attendance is 75%"
    )

    assert trace["reference_answer"] is None
    assert trace["relevant_context_ids"] is None
    assert trace["citation_ids"] == ["doc-1"]

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalExecution)
        ).all() == []

        assert db.scalars(
            select(ExternalRAGRun)
        ).all() == []


@pytest.mark.parametrize(
    "http_status,error_code",
    [
        (301, "redirect_blocked"),
        (401, "http_error"),
        (429, "http_error"),
        (500, "http_error"),
    ],
)
def test_connection_http_failure(
    workspace,
    monkeypatch,
    http_status,
    error_code,
):

    client, _ = workspace

    connection = create_connection(client)

    install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(
            http_status,
            json={"error": "External failure"},
        ),
    )

    response = client.post(
        connection_url(connection["id"]) + "/test",
        json={"question": "Test question"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is False
    assert data["error_code"] == error_code
    assert data["http_status_code"] == http_status
    assert data["trace"] is None


def test_connection_mapping_failure(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    connection = create_connection(client)

    install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={"unexpected": "response"},
        ),
    )

    response = client.post(
        connection_url(connection["id"]) + "/test",
        json={"question": "Test question"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is False
    assert response.json()["error_code"] == (
        "response_mapping_error"
    )


def test_connection_revalidates_endpoint(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    connection = create_connection(client)

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        "",
    )

    response = client.post(
        connection_url(connection["id"]) + "/test",
        json={"question": "Test question"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is False
    assert response.json()["error_code"] == (
        "endpoint_blocked"
    )


def test_blank_test_question(workspace):

    client, _ = workspace

    connection = create_connection(client)

    response = client.post(
        connection_url(connection["id"]) + "/test",
        json={"question": " "},
    )

    assert response.status_code == 422


def test_project_deletion_cleans_external_records(
    workspace,
):

    client, engine = workspace

    connection = create_connection(client)

    seed_execution(engine, connection)

    other_connection = create_connection(client)

    response = client.delete(
        f"/api/projects/{connection['project_id']}"
    )

    assert response.status_code == 204

    with Session(engine) as db:

        for model in (
            ExternalExecutionResult,
            ExternalExecution,
            ExternalRAGTraceRecord,
            ExternalRAGRun,
        ):

            assert db.scalars(
                select(model)
            ).all() == []

        connections = db.scalars(
            select(ExternalConnection)
        ).all()

        assert len(connections) == 1
        assert connections[0].id == (
            other_connection["id"]
        )


@pytest.mark.parametrize(
    "execution_status",
    ["pending", "running"],
)
def test_project_with_active_execution(
    workspace,
    execution_status,
):

    client, engine = workspace

    connection = create_connection(client)

    seed_execution(
        engine,
        connection,
        execution_status=execution_status,
    )

    response = client.delete(
        f"/api/projects/{connection['project_id']}"
    )

    assert response.status_code == 409

    assert client.get(
        connection_url(connection["id"])
    ).status_code == 200
