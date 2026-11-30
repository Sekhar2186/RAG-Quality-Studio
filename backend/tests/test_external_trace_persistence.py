
import httpx
import pytest

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.external_execution import (
    ExternalExecution,
)

from app.models.external_rag import (
    ExternalRAGRun,
    ExternalRAGTraceRecord,
)

from app.services import external_execution_service

from app.services import (
    external_trace_persistence_service,
)

from app.services.external_trace_persistence_service import (
    persist_execution_traces,
    TracePersistenceError,
)

from test_external_executions_api import (
    workspace,
    setup_benchmark,
    install_transport,
    success_handler,
    start_execution,
)


def create_completed_execution(
    workspace,
    monkeypatch,
    count=3,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        count=count,
    )

    install_transport(
        monkeypatch,
        success_handler,
    )

    return start_execution(
        client,
        benchmark,
    )


def create_unpromoted_execution(
    workspace,
    monkeypatch,
):

    with monkeypatch.context() as patch:

        def unavailable_persistence(**kwargs):

            raise RuntimeError(
                "Simulated persistence failure"
            )

        patch.setattr(
            external_execution_service,
            "persist_execution_traces",
            unavailable_persistence,
        )

        data = create_completed_execution(
            workspace,
            patch,
        )

    assert data["status"] == "completed"

    assert data["external_run_id"] is None

    return data


def test_automatic_trace_persistence(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    assert data["status"] == "completed"

    assert data["external_run_id"] is not None

    with Session(engine) as db:

        run = db.get(
            ExternalRAGRun,
            data["external_run_id"],
        )

        assert run is not None

        assert run.source_type == "live_http"

        assert run.trace_count == 3

        assert len(run.traces) == 3

        assert run.project_id == data["project_id"]


def test_external_run_api_compatibility(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    assert response.status_code == 200

    run = response.json()

    assert run["source_type"] == "live_http"

    assert run["trace_count"] == 3

    assert len(run["traces"]) == 3

    assert run["source_name"] == "Benchmark Run"


def test_external_run_listing(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs",
        params={
            "project_id": data["project_id"]
        },
    )

    assert response.status_code == 200

    runs = response.json()

    assert len(runs) == 1

    assert runs[0]["id"] == (
        data["external_run_id"]
    )


def test_trace_content_preservation(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    traces = response.json()["traces"]

    fields = [
        "question",
        "generated_answer",
        "reference_answer",
        "retrieved_contexts",
        "citation_ids",
        "relevant_context_ids",
        "generation_time_seconds",
    ]

    for trace, result in zip(
        traces,
        data["results"],
    ):

        original = result["normalized_trace"]

        for field in fields:

            assert trace[field] == original[field]


def test_run_provenance_metadata(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    metadata = response.json()[
        "source_metadata"
    ]

    assert metadata["collection_method"] == (
        "live_http"
    )

    assert metadata["execution_id"] == data["id"]

    assert metadata["connection_id"] == (
        data["connection_id"]
    )

    assert metadata["dataset_id"] == (
        data["dataset_id"]
    )

    assert metadata["total_questions"] == 3

    assert metadata["successful_questions"] == 3

    assert metadata["failed_questions"] == 0

    assert metadata["execution_coverage"] == 1.0


def test_trace_provenance_metadata(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    trace = response.json()["traces"][0]

    result = data["results"][0]

    metadata = trace["metadata"]

    assert metadata["execution_id"] == data["id"]

    assert metadata["execution_result_id"] == (
        result["id"]
    )

    assert metadata["example_id"] == (
        result["example_id"]
    )

    assert metadata["http_status_code"] == 200

    assert metadata["request_duration_seconds"] == (
        result["request_duration_seconds"]
    )


def test_request_duration_not_generation_time(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    trace = response.json()["traces"][0]

    assert trace["generation_time_seconds"] is None

    assert (
        trace["metadata"][
            "request_duration_seconds"
        ] >= 0
    )


def test_idempotent_persistence(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    for _ in range(3):

        response = client.post(
            "/api/external-executions/"
            f"{data['id']}/persist"
        )

        assert response.status_code == 200

        assert response.json()[
            "external_run_id"
        ] == data["external_run_id"]

    with Session(engine) as db:

        assert len(
            db.scalars(
                select(ExternalRAGRun)
            ).all()
        ) == 1

        assert len(
            db.scalars(
                select(ExternalRAGTraceRecord)
            ).all()
        ) == 3


def test_manual_recovery(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    assert data["error_message"] is not None

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 200

    recovered = response.json()

    assert recovered["external_run_id"] is not None

    assert recovered["error_message"] is None

    assert recovered["status"] == "completed"

    assert recovered["results"] == data["results"]


def test_recovery_does_not_repeat_http_requests(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    calls = []

    def forbidden_connector(**kwargs):

        calls.append(kwargs)

        raise AssertionError(
            "HTTP request must not be repeated"
        )

    monkeypatch.setattr(
        external_execution_service,
        "execute_external_question",
        forbidden_connector,
    )

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 200

    assert calls == []


def test_partial_execution_not_promoted(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    benchmark = setup_benchmark(workspace)

    calls = 0

    def handler(request):

        nonlocal calls

        calls += 1

        if calls == 2:

            return httpx.Response(500)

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

    assert data["external_run_id"] is None

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalRAGRun)
        ).all() == []


def test_failed_execution_not_promoted(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    benchmark = setup_benchmark(workspace)

    install_transport(
        monkeypatch,
        lambda request: httpx.Response(503),
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["status"] == "failed"

    assert data["external_run_id"] is None

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "execution_status",
    ["pending", "running"],
)
def test_active_execution_not_promoted(
    workspace,
    monkeypatch,
    execution_status,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        execution.status = execution_status

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


def test_missing_execution(
    workspace,
):

    client, _ = workspace

    response = client.post(
        "/api/external-executions/999999/persist"
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "field,value",
    [
        ("total_count", 0),
        ("completed_count", 2),
        ("successful_count", 2),
        ("failed_count", 1),
    ],
)
def test_inconsistent_execution_counts(
    workspace,
    monkeypatch,
    field,
    value,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        setattr(
            execution,
            field,
            value,
        )

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "field,value",
    [
        ("question", "Different question"),
        ("reference_answer", "Different reference"),
        ("relevant_context_ids", ["different-id"]),
        ("generated_answer", None),
    ],
)
def test_invalid_or_inconsistent_trace(
    workspace,
    monkeypatch,
    field,
    value,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        result = execution.results[0]

        trace = dict(
            result.normalized_trace
        )

        trace[field] = value

        result.normalized_trace = trace

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalRAGRun)
        ).all() == []


def test_missing_normalized_trace(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        execution.results[0].normalized_trace = None

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


def test_duplicate_example_ids(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        execution.results[1].example_id = (
            execution.results[0].example_id
        )

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "evidence",
    [
        None,
        [],
    ],
)
def test_missing_and_empty_evidence_preserved(
    workspace,
    monkeypatch,
    evidence,
):

    client, _ = workspace

    benchmark = setup_benchmark(
        workspace,
        count=1,
    )

    install_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={
                "answer": "Live answer",
                "retrieved_contexts": evidence,
                "citation_ids": evidence,
            },
        ),
    )

    data = start_execution(
        client,
        benchmark,
    )

    assert data["external_run_id"] is not None

    response = client.get(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}"
    )

    trace = response.json()["traces"][0]

    assert trace["retrieved_contexts"] == evidence

    assert trace["citation_ids"] == evidence


def test_atomic_transaction_rollback(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        def failing_commit():

            raise RuntimeError(
                "Simulated commit failure"
            )

        with monkeypatch.context() as patch:

            patch.setattr(
                db,
                "commit",
                failing_commit,
            )

            with pytest.raises(RuntimeError):

                persist_execution_traces(
                    db,
                    data["id"],
                )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        assert execution.external_run_id is None

        assert execution.status == "completed"

        assert len(execution.results) == 3

        assert db.scalars(
            select(ExternalRAGRun)
        ).all() == []

        assert db.scalars(
            select(ExternalRAGTraceRecord)
        ).all() == []

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 200


def test_missing_benchmark_snapshot(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_unpromoted_execution(
        workspace,
        monkeypatch,
    )

    with Session(engine) as db:

        execution = db.get(
            ExternalExecution,
            data["id"],
        )

        execution.configuration_snapshot = {}

        db.commit()

    response = client.post(
        "/api/external-executions/"
        f"{data['id']}/persist"
    )

    assert response.status_code == 409


def test_existing_evaluation_api_compatibility(
    workspace,
    monkeypatch,
):

    client, _ = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.post(
        "/api/external-rag/runs/"
        f"{data['external_run_id']}/evaluate",
        params={
            "k": 3,
            "include_semantic": False,
            "include_faithfulness": False,
            "include_diagnosis": False,
            "include_advice": False,
        },
    )

    assert response.status_code == 200

    evaluation = response.json()

    assert evaluation["run_id"] == (
        data["external_run_id"]
    )

    assert evaluation["trace_count"] == 3

    assert len(evaluation["results"]) == 3

    assert evaluation["report_id"] is not None


def test_project_deletion_cleans_promoted_run(
    workspace,
    monkeypatch,
):

    client, engine = workspace

    data = create_completed_execution(
        workspace,
        monkeypatch,
    )

    response = client.delete(
        "/api/projects/"
        f"{data['project_id']}"
    )

    assert response.status_code == 204

    with Session(engine) as db:

        assert db.scalars(
            select(ExternalExecution)
        ).all() == []

        assert db.scalars(
            select(ExternalRAGRun)
        ).all() == []

        assert db.scalars(
            select(ExternalRAGTraceRecord)
        ).all() == []
