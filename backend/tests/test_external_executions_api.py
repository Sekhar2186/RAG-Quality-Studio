
import json

import httpx
import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app

from app.models.dataset import EvaluationExample

from app.models.external_execution import (
    ExternalExecution,
    ExternalExecutionResult,
)

from app.models.external_rag import (
    ExternalRAGRun,
)

from app.services.external_http_service import (
    execute_external_question,
)

from app.services import external_execution_service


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

    Base.metadata.create_all(bind=engine)

    def override_get_db():

        with Session(engine) as session:

            yield session

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as client:

            yield client, engine

    finally:

        app.dependency_overrides.pop(
            get_db,
            None,
        )

        Base.metadata.drop_all(bind=engine)

        engine.dispose()


def create_project(client):

    response = client.post(
        "/api/projects/",
        json={
            "name": "Benchmark Test Project"
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def create_connection(
    client,
    project_id,
):

    response = client.post(
        "/api/external-connections/",
        json={
            "project_id": project_id,
            "name": "Benchmark RAG",
            "endpoint_url": (
                "http://127.0.0.1:9000/ask"
            ),
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def create_dataset(
    client,
    engine,
    project_id,
    count=3,
):

    response = client.post(
        "/api/datasets/",
        json={
            "project_id": project_id,
            "name": "Benchmark Dataset",
        },
    )

    assert response.status_code == 201

    dataset_id = response.json()["id"]

    with Session(engine) as db:

        for index in range(count):

            db.add(
                EvaluationExample(
                    dataset_id=dataset_id,
                    question=f"Question {index + 1}",
                    reference_answer=(
                        f"Reference {index + 1}"
                    ),
                    generated_answer=(
                        "Old generated answer"
                    ),
                    retrieved_contexts=[
                        {
                            "id": "old-context",
                            "text": "Old context",
                        }
                    ],
                    relevant_context_ids=[
                        f"doc-{index + 1}"
                    ],
                    citation_ids=[
                        "old-citation"
                    ],
                )
            )

        db.commit()

    return dataset_id


def setup_benchmark(
    workspace,
    count=3,
):

    client, engine = workspace

    project_id = create_project(client)

    connection_id = create_connection(
        client,
        project_id,
    )

    dataset_id = create_dataset(
        client,
        engine,
        project_id,
        count=count,
    )

    return {
        "project_id": project_id,
        "connection_id": connection_id,
        "dataset_id": dataset_id,
    }


def execution_payload(
    benchmark,
    **overrides,
):

    payload = {
        "connection_id": (
            benchmark["connection_id"]
        ),
        "dataset_id": (
            benchmark["dataset_id"]
        ),
        "source_name": "Benchmark Run",
        "max_questions": 10,
    }

    payload.update(overrides)

    return payload


def install_transport(
    monkeypatch,
    handler,
):

    def execute_with_mock(**kwargs):

        return execute_external_question(
            **kwargs,
            transport=httpx.MockTransport(
                handler
            ),
        )

    monkeypatch.setattr(
        external_execution_service,
        "execute_external_question",
        execute_with_mock,
    )


def success_handler(request):

    payload = json.loads(
        request.content
    )

    question = payload["question"]

    index = question.split()[-1]

    return httpx.Response(
        200,
        json={
            "answer": f"Live answer {index}",
            "retrieved_contexts": [
                {
                    "id": f"doc-{index}",
                    "text": f"Live evidence {index}",
                }
            ],
            "citation_ids": [
                f"doc-{index}"
            ],
        },
    )


def start_execution(
    client,
    benchmark,
    **overrides,
):

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark,
            **overrides,
        ),
    )

    assert response.status_code == 201

    return response.json()


def test_successful_execution(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "completed"
    assert data["total_count"] == 3
    assert data["completed_count"] == 3
    assert data["successful_count"] == 3
    assert data["failed_count"] == 0

    assert data["started_at"] is not None
    assert data["completed_at"] is not None

    assert data["external_run_id"] is not None

    assert len(data["results"]) == 3

    for result in data["results"]:

        assert result["status"] == "success"

        assert (
            result["request_duration_seconds"]
            >= 0
        )

    with Session(engine) as db:

        assert len(
            db.scalars(
                select(ExternalExecutionResult)
            ).all()
        ) == 3

        runs = db.scalars(
            select(ExternalRAGRun)
        ).all()

        assert len(runs) == 1

        assert runs[0].id == data["external_run_id"]

        assert runs[0].source_type == "live_http"

        assert runs[0].trace_count == 3

        assert len(runs[0].traces) == 3


def test_ground_truth_isolation(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    received = []

    def handler(request):

        payload = json.loads(
            request.content
        )

        received.append(payload)

        return success_handler(request)

    install_transport(
        monkeypatch,
        handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert received == [
        {"question": "Question 1"},
        {"question": "Question 2"},
        {"question": "Question 3"},
    ]

    trace = data["results"][0][
        "normalized_trace"
    ]

    assert trace["reference_answer"] == (
        "Reference 1"
    )

    assert trace["relevant_context_ids"] == [
        "doc-1"
    ]


def test_previous_responses_are_ignored(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    trace = data["results"][0][
        "normalized_trace"
    ]

    assert trace["generated_answer"] == (
        "Live answer 1"
    )

    assert trace["retrieved_contexts"][0]["id"] == (
        "doc-1"
    )

    assert trace["citation_ids"] == [
        "doc-1"
    ]


def test_question_limit_and_order(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        count=5,
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
        max_questions=2,
    )

    assert data["total_count"] == 2

    assert [
        result["question"]
        for result in data["results"]
    ] == [
        "Question 1",
        "Question 2",
    ]


def test_limit_larger_than_dataset(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        count=2,
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
        max_questions=100,
    )

    assert data["total_count"] == 2
    assert data["successful_count"] == 2


def test_partial_execution(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    def handler(request):

        payload = json.loads(
            request.content
        )

        if payload["question"] == "Question 2":

            return httpx.Response(
                500,
                json={"error": "Failure"},
            )

        return success_handler(request)

    install_transport(
        monkeypatch,
        handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == (
        "partially_completed"
    )

    assert data["completed_count"] == 3
    assert data["successful_count"] == 2
    assert data["failed_count"] == 1

    assert [
        result["status"]
        for result in data["results"]
    ] == [
        "success",
        "failed",
        "success",
    ]

    failure = data["results"][1]

    assert failure["error_code"] == "http_error"
    assert failure["http_status_code"] == 500
    assert failure["normalized_trace"] is None


def test_all_requests_fail(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        lambda request: httpx.Response(
            503,
            json={"error": "Unavailable"},
        ),
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "failed"
    assert data["completed_count"] == 3
    assert data["successful_count"] == 0
    assert data["failed_count"] == 3
    assert data["error_message"] is not None


def test_timeout_handling(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    def handler(request):

        raise httpx.ReadTimeout(
            "Timeout",
            request=request,
        )

    install_transport(
        monkeypatch,
        handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "failed"

    assert all(
        result["error_code"]
        == "request_timeout"
        for result in data["results"]
    )


def test_mapping_failure(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={"unexpected": "response"},
        ),
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["failed_count"] == 3

    assert all(
        result["error_code"]
        == "response_mapping_error"
        for result in data["results"]
    )


def test_unexpected_connector_failure(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    def broken_connector(**kwargs):

        raise RuntimeError(
            "Unexpected error"
        )

    monkeypatch.setattr(
        external_execution_service,
        "execute_external_question",
        broken_connector,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "failed"
    assert data["failed_count"] == 3

    assert all(
        result["error_code"]
        == "unexpected_connector_error"
        for result in data["results"]
    )


def test_empty_dataset(
    workspace,
):

    client, engine = workspace

    benchmark = setup_benchmark(
        workspace,
        count=0,
    )

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark
        ),
    )

    assert response.status_code == 422

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalExecution)
        ).all() == []


@pytest.mark.parametrize(
    "field",
    ["connection_id", "dataset_id"],
)
def test_missing_resource(
    workspace,
    field,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark,
            **{field: 999999},
        ),
    )

    assert response.status_code == 404


def test_cross_project_execution(
    workspace,
):

    client, engine = workspace

    benchmark = setup_benchmark(
        workspace
    )

    other_project = create_project(
        client
    )

    other_dataset = create_dataset(
        client,
        engine,
        other_project,
    )

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark,
            dataset_id=other_dataset,
        ),
    )

    assert response.status_code == 422


def test_blocked_endpoint(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    benchmark = setup_benchmark(
        workspace
    )

    monkeypatch.setenv(
        "RAG_ALLOWED_ENDPOINTS",
        "",
    )

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark
        ),
    )

    assert response.status_code == 422

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalExecution)
        ).all() == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"max_questions": 0},
        {"max_questions": 101},
        {"source_name": ""},
        {"source_name": " "},
        {"connection_id": 0},
        {"dataset_id": 0},
        {"unknown_field": True},
    ],
)
def test_invalid_execution_request(
    workspace,
    overrides,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    response = client.post(
        "/api/external-executions/",
        json=execution_payload(
            benchmark,
            **overrides,
        ),
    )

    assert response.status_code == 422


def test_configuration_snapshot(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    snapshot = data[
        "configuration_snapshot"
    ]

    assert snapshot["source_name"] == (
        "Benchmark Run"
    )

    assert snapshot["execution_strategy"] == (
        "sequential"
    )

    assert snapshot["connection"]["name"] == (
        "Benchmark RAG"
    )

    assert len(
        snapshot["benchmark_examples"]
    ) == 3

    response = client.patch(
        "/api/external-connections/"
        f"{benchmark['connection_id']}",
        json={
            "name": "Modified Connection",
            "timeout_seconds": 60,
        },
    )

    assert response.status_code == 200

    response = client.get(
        "/api/external-executions/"
        f"{data['id']}"
    )

    assert response.status_code == 200

    assert response.json()[
        "configuration_snapshot"
    ] == snapshot


def test_get_execution(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    data = start_execution(
        client,
        benchmark,
    )

    response = client.get(
        "/api/external-executions/"
        f"{data['id']}"
    )

    assert response.status_code == 200
    assert response.json() == data


def test_missing_execution(
    workspace,
):

    client, _ = workspace

    response = client.get(
        "/api/external-executions/999999"
    )

    assert response.status_code == 404


def test_list_executions(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    first = start_execution(
        client,
        benchmark,
    )

    second = start_execution(
        client,
        benchmark,
    )

    response = client.get(
        "/api/external-executions/"
    )

    assert response.status_code == 200

    records = response.json()

    assert len(records) == 2

    assert records[0]["id"] == second["id"]
    assert records[1]["id"] == first["id"]


@pytest.mark.parametrize(
    "filter_field",
    [
        "project_id",
        "connection_id",
        "dataset_id",
    ],
)
def test_execution_filters(
    workspace,
    monkeypatch,
    filter_field,
):

    client, _ = workspace

    first = setup_benchmark(
        workspace
    )

    second = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    first_run = start_execution(
        client,
        first,
    )

    start_execution(
        client,
        second,
    )

    response = client.get(
        "/api/external-executions/",
        params={
            filter_field: first[filter_field]
        },
    )

    assert response.status_code == 200

    assert len(response.json()) == 1

    assert response.json()[0]["id"] == (
        first_run["id"]
    )


def test_execution_status_filter(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    successful = start_execution(
        client,
        benchmark,
    )

    install_transport(
        monkeypatch,
        lambda request: httpx.Response(
            500
        ),
    )

    start_execution(
        client,
        benchmark,
    )

    response = client.get(
        "/api/external-executions/",
        params={
            "status": "completed"
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    assert response.json()[0]["id"] == (
        successful["id"]
    )


def test_execution_pagination(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    first = start_execution(
        client,
        benchmark,
    )

    start_execution(
        client,
        benchmark,
    )

    response = client.get(
        "/api/external-executions/",
        params={
            "limit": 1,
            "offset": 1,
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    assert response.json()[0]["id"] == (
        first["id"]
    )


@pytest.mark.parametrize(
    "params",
    [
        {"project_id": 0},
        {"connection_id": 0},
        {"dataset_id": 0},
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"status": "unknown"},
    ],
)
def test_invalid_list_parameters(
    workspace,
    params,
):

    client, _ = workspace

    response = client.get(
        "/api/external-executions/",
        params=params,
    )

    assert response.status_code == 422


def test_dataset_deletion_protection(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    start_execution(
        client,
        benchmark,
    )

    response = client.delete(
        "/api/datasets/"
        f"{benchmark['dataset_id']}"
    )

    assert response.status_code == 409


def test_unused_dataset_deletion(
    workspace,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    response = client.delete(
        "/api/datasets/"
        f"{benchmark['dataset_id']}"
    )

    assert response.status_code == 204


def test_connection_deletion_protection(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    start_execution(
        client,
        benchmark,
    )

    response = client.delete(
        "/api/external-connections/"
        f"{benchmark['connection_id']}"
    )

    assert response.status_code == 409


def test_project_deletion_after_execution(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    start_execution(
        client,
        benchmark,
    )

    response = client.delete(
        "/api/projects/"
        f"{benchmark['project_id']}"
    )

    assert response.status_code == 204

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalExecution)
        ).all() == []

        assert db.scalars(
            select(ExternalExecutionResult)
        ).all() == []


def test_internal_failure_preserves_results(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    original_persist = (
        external_execution_service
        .persist_execution_result
    )

    calls = 0

    def failing_persist(*args, **kwargs):

        nonlocal calls

        calls += 1

        if calls == 2:

            raise RuntimeError(
                "Simulated persistence failure"
            )

        return original_persist(
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        external_execution_service,
        "persist_execution_result",
        failing_persist,
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "failed"
    assert data["total_count"] == 3
    assert data["completed_count"] == 1
    assert data["successful_count"] == 1
    assert len(data["results"]) == 1
    assert data["error_message"] is not None
