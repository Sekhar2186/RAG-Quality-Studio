
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def create_project(client):
    response = client.post(
        "/api/projects/",
        json={"name": "External RAG Test Project"},
    )

    assert response.status_code == 201

    return response.json()["id"]


def upload_json(client, project_id, payload):
    return client.post(
        "/api/external-rag/runs/import",
        params={"project_id": project_id},
        files={
            "file": (
                "external.json",
                json.dumps(payload),
                "application/json",
            )
        },
    )


def test_import_external_json_and_retrieve(client):
    project_id = create_project(client)

    payload = {
        "source_name": "College Chatbot",
        "metadata": {"version": "v1"},
        "traces": [
            {
                "question": "What is the deadline?",
                "generated_answer": "June 30",
                "reference_answer": "June 30",
                "retrieved_contexts": [
                    {
                        "id": "doc-1",
                        "text": "The deadline is June 30",
                    }
                ],
                "citation_ids": ["doc-1"],
                "relevant_context_ids": ["doc-1"],
                "generation_time_seconds": 1.5,
            }
        ],
    }

    response = upload_json(
        client,
        project_id,
        payload,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["imported_count"] == 1
    assert data["source_name"] == "College Chatbot"
    assert data["source_type"] == "json"
    assert data["source_metadata"]["version"] == "v1"

    run_id = data["id"]

    detail = client.get(
        f"/api/external-rag/runs/{run_id}"
    )

    assert detail.status_code == 200

    traces = detail.json()["traces"]

    assert len(traces) == 1
    assert traces[0]["question"] == "What is the deadline?"
    assert traces[0]["retrieved_contexts"][0]["id"] == "doc-1"
    assert traces[0]["citation_ids"] == ["doc-1"]
    assert traces[0]["generation_time_seconds"] == 1.5


def test_missing_evidence_preserved(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Minimal RAG",
            "traces": [
                {
                    "question": "What is RAG?",
                    "generated_answer": "Retrieval AI",
                }
            ],
        },
    )

    assert response.status_code == 201

    detail = client.get(
        f"/api/external-rag/runs/{response.json()['id']}"
    )

    trace = detail.json()["traces"][0]

    assert trace["reference_answer"] is None
    assert trace["retrieved_contexts"] is None
    assert trace["citation_ids"] is None
    assert trace["relevant_context_ids"] is None
    assert trace["generation_time_seconds"] is None


def test_empty_contexts_preserved(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Empty Retrieval",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                    "retrieved_contexts": [],
                    "citation_ids": [],
                }
            ],
        },
    )

    assert response.status_code == 201

    detail = client.get(
        f"/api/external-rag/runs/{response.json()['id']}"
    )

    trace = detail.json()["traces"][0]

    assert trace["retrieved_contexts"] == []
    assert trace["citation_ids"] == []


def test_import_external_csv(client):
    project_id = create_project(client)

    content = (
        "question,generated_answer\n"
        "What is RAG?,Retrieval AI\n"
    )

    response = client.post(
        "/api/external-rag/runs/import",
        params={"project_id": project_id},
        files={
            "file": (
                "my_chatbot.csv",
                content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 201
    assert response.json()["source_name"] == "my_chatbot"
    assert response.json()["source_type"] == "csv"
    assert response.json()["imported_count"] == 1


def test_import_nonexistent_project(client):
    response = upload_json(
        client,
        999999,
        {
            "source_name": "Test",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                }
            ],
        },
    )

    assert response.status_code == 404


def test_invalid_upload_rejected(client):
    project_id = create_project(client)

    response = client.post(
        "/api/external-rag/runs/import",
        params={"project_id": project_id},
        files={
            "file": (
                "invalid.json",
                "not valid json",
                "application/json",
            )
        },
    )

    assert response.status_code == 422


def test_invalid_trace_does_not_create_run(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Invalid",
            "traces": [
                {
                    "question": " ",
                    "generated_answer": "Answer",
                }
            ],
        },
    )

    assert response.status_code == 422

    runs = client.get(
        "/api/external-rag/runs",
        params={"project_id": project_id},
    )

    assert runs.status_code == 200
    assert runs.json() == []


def test_list_runs_filtered_by_project(client):
    first_project = create_project(client)
    second_project = create_project(client)

    payload = {
        "source_name": "Test RAG",
        "traces": [
            {
                "question": "Question",
                "generated_answer": "Answer",
            }
        ],
    }

    assert upload_json(
        client,
        first_project,
        payload,
    ).status_code == 201

    assert upload_json(
        client,
        second_project,
        payload,
    ).status_code == 201

    response = client.get(
        "/api/external-rag/runs",
        params={"project_id": first_project},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["project_id"] == first_project


def test_missing_run_returns_404(client):
    response = client.get(
        "/api/external-rag/runs/999999"
    )

    assert response.status_code == 404


def test_invalid_project_id_rejected(client):
    response = client.get(
        "/api/external-rag/runs",
        params={"project_id": -1},
    )

    assert response.status_code == 422


def test_evaluate_imported_run(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Evaluation Test RAG",
            "traces": [
                {
                    "question": "What is the attendance requirement?",
                    "generated_answer": "75%",
                    "reference_answer": "75%",
                    "retrieved_contexts": [
                        {
                            "id": "doc-1",
                            "text": "Attendance is 75%",
                        },
                        {
                            "id": "doc-2",
                            "text": "Library information",
                        },
                    ],
                    "relevant_context_ids": ["doc-1"],
                    "citation_ids": ["doc-1"],
                    "generation_time_seconds": 1.2,
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"k": 2},
    )

    assert evaluation.status_code == 200

    data = evaluation.json()

    assert data["run_id"] == run_id
    assert data["k"] == 2
    assert data["trace_count"] == 1

    metrics = data["results"][0]["metrics"]

    assert metrics["precision_at_k"] == 0.5
    assert metrics["recall_at_k"] == 1.0
    assert metrics["reciprocal_rank"] == 1.0
    assert metrics["exact_match"] == 1.0
    assert metrics["citation_validity"] == 1.0

    assert data["summary"]["exact_match"]["mean"] == 1.0
    assert (
        data["summary"]["exact_match"]["evaluated_count"]
        == 1
    )


def test_evaluate_run_with_missing_evidence(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Minimal External RAG",
            "traces": [
                {
                    "question": "What is RAG?",
                    "generated_answer": "Retrieval AI",
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate"
    )

    assert evaluation.status_code == 200

    data = evaluation.json()
    metrics = data["results"][0]["metrics"]

    assert metrics["exact_match"] is None
    assert metrics["precision_at_k"] is None
    assert metrics["recall_at_k"] is None
    assert metrics["citation_validity"] is None

    assert data["summary"]["exact_match"]["mean"] is None
    assert (
        data["summary"]["exact_match"]["evaluated_count"]
        == 0
    )


def test_evaluate_nonexistent_run(client):
    response = client.post(
        "/api/external-rag/runs/999999/evaluate"
    )

    assert response.status_code == 404


def test_evaluate_invalid_k(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "K Validation RAG",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                }
            ],
        },
    )

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"k": 0},
    )

    assert evaluation.status_code == 422


def test_evaluation_does_not_modify_imported_traces(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Read Only Evaluation",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                    "reference_answer": "Answer",
                }
            ],
        },
    )

    run_id = response.json()["id"]

    before = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate"
    )

    assert evaluation.status_code == 200

    after = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    assert before == after


def test_api_semantic_enabled(client, monkeypatch):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda generated, reference: 0.91,
    )

    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Semantic Test RAG",
            "traces": [
                {
                    "question": "What is the requirement?",
                    "generated_answer": "75 percent",
                    "reference_answer": "75%",
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_semantic": "true"},
    )

    assert evaluation.status_code == 200

    data = evaluation.json()

    assert data["include_semantic"] is True
    assert (
        data["results"][0]["metrics"]["semantic_similarity"]
        == 0.91
    )
    assert (
        data["summary"]["semantic_similarity"]["evaluated_count"]
        == 1
    )


def test_api_semantic_disabled(client, monkeypatch):
    from app.services import external_evaluation_service as service

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Semantic model should not run")

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fail_if_called,
    )

    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Fast Evaluation",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                    "reference_answer": "Answer",
                }
            ],
        },
    )

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate"
    )

    assert evaluation.status_code == 200
    assert evaluation.json()["include_semantic"] is False
    assert (
        evaluation.json()["results"][0]["metrics"][
            "semantic_similarity"
        ]
        is None
    )


def test_api_faithfulness_enabled(client, monkeypatch):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        lambda **kwargs: {
            "faithfulness_score": 1.0,
            "supported_claims": 1,
            "contradicted_claims": 0,
            "unverifiable_claims": 0,
            "total_claims": 1,
            "claims": [
                {
                    "claim": "Attendance is 75%",
                    "verdict": "supported",
                    "reason": "Confirmed by document",
                }
            ],
        },
    )

    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Faithfulness Test RAG",
            "traces": [
                {
                    "question": "What is attendance?",
                    "generated_answer": "Attendance is 75%",
                    "retrieved_contexts": [
                        {
                            "id": "doc-1",
                            "text": "Attendance is 75%",
                        }
                    ],
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_faithfulness": "true"},
    )

    assert evaluation.status_code == 200

    data = evaluation.json()

    assert data["include_faithfulness"] is True
    assert (
        data["results"][0]["metrics"]["faithfulness_score"]
        == 1.0
    )
    assert (
        data["results"][0]["faithfulness_details"]["claims"][0][
            "verdict"
        ]
        == "supported"
    )


def test_api_faithfulness_missing_evidence(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Missing Evidence RAG",
            "traces": [
                {
                    "question": "What is RAG?",
                    "generated_answer": "Retrieval AI",
                }
            ],
        },
    )

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_faithfulness": "true"},
    )

    assert evaluation.status_code == 200

    result = evaluation.json()["results"][0]

    assert result["metrics"]["faithfulness_score"] is None
    assert result["faithfulness_details"] is None
    assert result["evaluation_errors"][0]["metric"] == (
        "faithfulness_score"
    )


def test_api_diagnosis_detects_invalid_citation(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Citation Failure Test",
            "traces": [
                {
                    "question": "What is attendance?",
                    "generated_answer": "75%",
                    "reference_answer": "75%",
                    "retrieved_contexts": [
                        {
                            "id": "doc-1",
                            "text": "Attendance is 75%",
                        }
                    ],
                    "citation_ids": ["doc-9"],
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_diagnosis": "true"},
    )

    assert evaluation.status_code == 200

    data = evaluation.json()
    diagnosis = data["results"][0]["diagnosis"]

    assert diagnosis["finding_count"] == 1
    assert diagnosis["findings"][0]["code"] == (
        "invalid_citations"
    )
    assert data["diagnosis_summary"]["total_findings"] == 1


def test_api_diagnosis_missing_evidence(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Missing Evidence Test",
            "traces": [
                {
                    "question": "What is RAG?",
                    "generated_answer": "Retrieval AI",
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_diagnosis": "true"},
    )

    assert evaluation.status_code == 200

    diagnosis = evaluation.json()["results"][0]["diagnosis"]

    assert diagnosis["failure_type"] == (
        "insufficient_evidence"
    )
    assert diagnosis["finding_count"] == 0


def test_api_diagnosis_disabled_by_default(client):
    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Default Evaluation Test",
            "traces": [
                {
                    "question": "Question",
                    "generated_answer": "Answer",
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate"
    )

    assert evaluation.status_code == 200

    data = evaluation.json()

    assert data["include_diagnosis"] is False
    assert "diagnosis_summary" not in data
    assert "diagnosis" not in data["results"][0]



def test_api_diagnosis_with_faithfulness(
    client,
    monkeypatch,
):
    from app.services import external_evaluation_service as service

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        lambda **kwargs: {
            "faithfulness_score": 0.5,
            "supported_claims": 1,
            "contradicted_claims": 0,
            "unverifiable_claims": 1,
            "total_claims": 2,
            "claims": [
                {
                    "claim": "Attendance must be 75%",
                    "verdict": "supported",
                    "reason": "Attendance policy supports this claim",
                },
                {
                    "claim": "There is a penalty",
                    "verdict": "not_enough_information",
                    "reason": "No penalty evidence",
                },
            ],
            "numerical_audit": {
                "status": "no_discrepancy_detected",
                "requires_review": False,
                "original_values": ["75"],
                "extracted_values": ["75"],
                "missing_values": [],
                "introduced_values": [],
                "reason": "Detected numerical values are preserved.",
            },
        },
    )

    project_id = create_project(client)

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Grounding Failure Test",
            "traces": [
                {
                    "question": "What is the attendance policy?",
                    "generated_answer": (
                        "Attendance must be 75%. "
                        "There is a penalty."
                    ),
                    "retrieved_contexts": [
                        {
                            "id": "doc-1",
                            "text": "Attendance must be 75%",
                        }
                    ],
                }
            ],
        },
    )

    assert response.status_code == 201

    run_id = response.json()["id"]

    evaluation = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={
            "include_faithfulness": "true",
            "include_diagnosis": "true",
        },
    )

    assert evaluation.status_code == 200

    result = evaluation.json()["results"][0]

    reliability = result["faithfulness_reliability"]

    assert reliability["status"] == "provisional"
    assert reliability["raw_score"] == 0.5
    assert reliability["diagnostic_score"] == 0.5
    assert reliability["usable_for_diagnosis"] is True
    assert reliability["requires_review"] is False

    diagnosis = result["diagnosis"]

    assert diagnosis["faithfulness_used_for_diagnosis"] is True

    assert diagnosis["requires_evaluator_review"] is False

    assert diagnosis["finding_count"] == 1

    assert diagnosis["findings"][0]["code"] == (
        "unsupported_claim"
    )

    assert diagnosis["findings"][0]["severity"] == "medium"

    assert diagnosis["findings"][0]["evidence"]["claim"] == (
        "There is a penalty"
    )


def create_advisor_test_trace(**overrides):

    trace = {
        "question": "What is the attendance requirement?",
        "generated_answer": "Attendance must be 75%.",
        "reference_answer": "Attendance must be 75%.",
        "retrieved_contexts": [
            {
                "id": "doc-1",
                "text": "Attendance must be 75%.",
            }
        ],
        "relevant_context_ids": ["doc-1"],
        "citation_ids": ["doc-1"],
        "generation_time_seconds": 1.2,
    }

    trace.update(overrides)

    return trace


def create_advisor_test_run(client, traces=None):

    project_id = create_project(client)

    if traces is None:
        traces = [create_advisor_test_trace()]

    response = upload_json(
        client,
        project_id,
        {
            "source_name": "Improvement Advisor API Test",
            "traces": traces,
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def evaluate_advisor_test_run(
    client,
    run_id,
    **params,
):

    response = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params=params,
    )

    assert response.status_code == 200

    return response.json()


def get_advisor_recommendation_codes(result):

    return {
        recommendation["finding_code"]
        for recommendation in result[
            "improvement_plan"
        ]["recommendations"]
    }


def mock_advisor_faithfulness(
    monkeypatch,
    unsupported=False,
    numerical_warning=False,
    missing_audit=False,
):

    from app.services import (
        external_evaluation_service as service
    )

    def fake_evaluate(**kwargs):

        claims = [
            {
                "claim": "Attendance must be 75%.",
                "verdict": "supported",
                "reason": "Supported by attendance policy.",
            }
        ]

        if unsupported:

            claims.append(
                {
                    "claim": "Students must pay a penalty.",
                    "verdict": "not_enough_information",
                    "reason": "No penalty evidence was supplied.",
                }
            )

        if numerical_warning:

            claims[0]["claim"] = (
                "Attendance must be 85%."
            )

            claims[0]["verdict"] = "contradicted"

            claims[0]["reason"] = (
                "The supplied evidence specifies 75%."
            )

        supported = sum(
            claim["verdict"] == "supported"
            for claim in claims
        )

        contradicted = sum(
            claim["verdict"] == "contradicted"
            for claim in claims
        )

        unverifiable = sum(
            claim["verdict"] == "not_enough_information"
            for claim in claims
        )

        details = {
            "faithfulness_score": (
                supported / len(claims)
            ),
            "supported_claims": supported,
            "contradicted_claims": contradicted,
            "unverifiable_claims": unverifiable,
            "total_claims": len(claims),
            "claims": claims,
        }

        if not missing_audit:

            details["numerical_audit"] = {
                "status": (
                    "numerical_discrepancy"
                    if numerical_warning
                    else "no_discrepancy_detected"
                ),
                "requires_review": numerical_warning,
                "original_values": ["75"],
                "extracted_values": (
                    ["85"]
                    if numerical_warning
                    else ["75"]
                ),
                "missing_values": (
                    ["75"]
                    if numerical_warning
                    else []
                ),
                "introduced_values": (
                    ["85"]
                    if numerical_warning
                    else []
                ),
                "reason": (
                    "Numerical values changed during extraction."
                    if numerical_warning
                    else "Detected numerical values are preserved."
                ),
            }

        return details

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        fake_evaluate,
    )


@pytest.mark.parametrize(
    "include_diagnosis,include_advice",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_advisor_api_feature_combinations(
    client,
    include_diagnosis,
    include_advice,
):

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=include_diagnosis,
        include_advice=include_advice,
    )

    result = data["results"][0]

    assert data["include_diagnosis"] == (
        include_diagnosis
    )

    assert data["include_advice"] == include_advice

    assert ("diagnosis" in result) == (
        include_diagnosis
    )

    assert ("diagnosis_summary" in data) == (
        include_diagnosis
    )

    assert ("improvement_plan" in result) == (
        include_advice
    )

    assert "metrics" in result

    assert "faithfulness_summary" in data


def test_advisor_api_disabled_by_default(client):

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
    )

    assert data["include_advice"] is False

    assert "improvement_plan" not in (
        data["results"][0]
    )


def test_advisor_api_invalid_citations(client):

    trace = create_advisor_test_trace(
        citation_ids=["invalid-doc"],
    )

    run_id = create_advisor_test_run(
        client,
        [trace],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    result = data["results"][0]

    recommendations = result[
        "improvement_plan"
    ]["recommendations"]

    citation_advice = next(
        item
        for item in recommendations
        if item["finding_code"] == "invalid_citations"
    )

    assert citation_advice["component"] == "citation"

    assert citation_advice["priority"] == "high"

    assert citation_advice["validation"][
        "current_value"
    ] == 0.0

    assert citation_advice["validation"]["target"] == 1

    assert citation_advice["evidence"][0][
        "invalid_citation_ids"
    ] == ["invalid-doc"]


def test_advisor_api_retrieval_failure(client):

    trace = create_advisor_test_trace(
        relevant_context_ids=["doc-2"],
    )

    run_id = create_advisor_test_run(
        client,
        [trace],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
        include_diagnosis=True,
    )

    result = data["results"][0]

    assert result["metrics"]["recall_at_k"] == 0.0

    assert result["diagnosis"]["failure_type"] == (
        "retrieval_failure"
    )

    recommendations = result[
        "improvement_plan"
    ]["recommendations"]

    retrieval_advice = next(
        item
        for item in recommendations
        if item["finding_code"] == (
            "missing_relevant_contexts"
        )
    )

    assert "low_retrieval_recall" in (
        retrieval_advice["source_codes"]
    )

    assert retrieval_advice["priority"] == "high"


def test_advisor_api_missing_metrics(client):

    run_id = create_advisor_test_run(
        client,
        [
            {
                "question": "What is RAG?",
                "generated_answer": "Retrieval AI",
            }
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    result = data["results"][0]

    plan = result["improvement_plan"]

    assert get_advisor_recommendation_codes(
        result
    ) == {"evaluation_coverage_gap"}

    assert plan["failure_type"] == (
        "insufficient_evidence"
    )

    assert "recall_at_k" in (
        plan["unavailable_metrics"]
    )

    assert "faithfulness_score" in (
        plan["unavailable_metrics"]
    )


def test_advisor_api_healthy_evaluation(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda *args: 1.0,
    )

    mock_advisor_faithfulness(monkeypatch)

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_semantic=True,
        include_faithfulness=True,
        include_diagnosis=True,
        include_advice=True,
    )

    result = data["results"][0]

    plan = result["improvement_plan"]

    assert plan["recommendation_count"] == 0

    assert plan["recommendations"] == []

    assert plan["requires_evaluator_review"] is False

    assert result["diagnosis"]["failure_type"] == (
        "no_detected_failure"
    )

    assert data["faithfulness_summary"][
        "diagnostic_mean"
    ] == 1.0


def test_advisor_api_merges_grounding_recommendations(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda *args: 0.69,
    )

    mock_advisor_faithfulness(
        monkeypatch,
        unsupported=True,
    )

    trace = create_advisor_test_trace(
        generated_answer=(
            "Attendance must be 75%. "
            "Students must pay a penalty."
        )
    )

    run_id = create_advisor_test_run(
        client,
        [trace],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_semantic=True,
        include_faithfulness=True,
        include_diagnosis=True,
        include_advice=True,
    )

    result = data["results"][0]

    plan = result["improvement_plan"]

    assert plan["recommendation_count"] == 2

    assert plan["requires_evaluator_review"] is False

    recommendations = {
        item["finding_code"]: item
        for item in plan["recommendations"]
    }

    grounding = recommendations["unsupported_claim"]

    assert grounding["priority"] == "high"

    assert set(grounding["source_codes"]) == {
        "unsupported_claim",
        "low_faithfulness",
    }

    assert grounding["evidence_count"] == 2

    assert grounding["validation"]["current_value"] == 0.5

    assert grounding["validation"]["target"] == 1

    assert grounding["suggested_prompt"]

    relevance = recommendations[
        "reference_answer_mismatch"
    ]

    assert set(relevance["source_codes"]) == {
        "reference_answer_mismatch",
        "low_semantic_similarity",
    }


def test_advisor_api_numerical_warning(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(
        monkeypatch,
        numerical_warning=True,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_diagnosis=True,
        include_advice=True,
    )

    result = data["results"][0]

    reliability = result["faithfulness_reliability"]

    assert reliability["status"] == "requires_review"

    assert reliability["raw_score"] == 0.0

    assert reliability["diagnostic_score"] is None

    assert reliability["usable_for_diagnosis"] is False

    codes = get_advisor_recommendation_codes(result)

    assert "numerical_extraction_warning" in codes

    assert "low_faithfulness" not in codes

    assert "contradicted_claim" not in codes

    assert "unsupported_claim" not in codes

    assert result["improvement_plan"][
        "requires_evaluator_review"
    ] is True

    assert result["diagnosis"][
        "faithfulness_used_for_diagnosis"
    ] is False

    summary = data["faithfulness_summary"]

    assert summary["raw_mean"] == 0.0

    assert summary["diagnostic_mean"] is None

    assert summary["excluded_score_count"] == 1


def test_advisor_api_missing_integrity_audit(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(
        monkeypatch,
        missing_audit=True,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_advice=True,
    )

    result = data["results"][0]

    assert result["faithfulness_reliability"][
        "status"
    ] == "requires_review"

    codes = get_advisor_recommendation_codes(result)

    assert "faithfulness_reliability_review" in codes

    assert "low_faithfulness" not in codes

    assert result["improvement_plan"][
        "requires_evaluator_review"
    ] is True


def test_advisor_api_evaluation_execution_error(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    def failed_evaluation(**kwargs):

        raise service.FaithfulnessError(
            "Mock evaluator connection failed"
        )

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        failed_evaluation,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_advice=True,
    )

    result = data["results"][0]

    assert result["metrics"][
        "faithfulness_score"
    ] is None

    assert result["faithfulness_reliability"][
        "status"
    ] == "evaluation_failed"

    codes = get_advisor_recommendation_codes(result)

    assert "evaluation_execution_error" in codes

    assert "low_faithfulness" not in codes

    assert result["improvement_plan"][
        "requires_evaluator_review"
    ] is True


def test_advisor_api_mixed_reliability_aggregation(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    mock_advisor_faithfulness(monkeypatch)

    clean_evaluator = service.evaluate_contextual_faithfulness

    mock_advisor_faithfulness(
        monkeypatch,
        numerical_warning=True,
    )

    warning_evaluator = service.evaluate_contextual_faithfulness

    def mixed_evaluator(**kwargs):

        if kwargs["generated_answer"].startswith(
            "Policy:"
        ):
            return warning_evaluator(**kwargs)

        return clean_evaluator(**kwargs)

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        mixed_evaluator,
    )

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(),
            create_advisor_test_trace(
                question="What does the policy require?",
                generated_answer=(
                    "Policy: Attendance must be 75%."
                ),
                reference_answer=(
                    "Policy: Attendance must be 75%."
                ),
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_advice=True,
    )

    summary = data["faithfulness_summary"]

    assert summary["total_count"] == 2

    assert summary["raw_mean"] == 0.5

    assert summary["diagnostic_mean"] == 1.0

    assert summary["raw_evaluated_count"] == 2

    assert summary["diagnostic_evaluated_count"] == 1

    assert summary["excluded_score_count"] == 1

    assert summary["requires_review_count"] == 1

    assert summary["diagnostic_coverage"] == 0.5

    assert summary["status_counts"]["provisional"] == 1

    assert summary["status_counts"]["requires_review"] == 1


def test_advisor_api_multiple_trace_plans(client):

    traces = [
        create_advisor_test_trace(
            question="Citation question",
            citation_ids=["invalid-doc"],
        ),
        create_advisor_test_trace(
            question="Retrieval question",
            relevant_context_ids=["missing-doc"],
        ),
    ]

    run_id = create_advisor_test_run(
        client,
        traces,
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    assert data["trace_count"] == 2

    results = {
        result["question"]: result
        for result in data["results"]
    }

    citation_codes = get_advisor_recommendation_codes(
        results["Citation question"]
    )

    retrieval_codes = get_advisor_recommendation_codes(
        results["Retrieval question"]
    )

    assert "invalid_citations" in citation_codes

    assert "invalid_citations" not in retrieval_codes

    assert "missing_relevant_contexts" in retrieval_codes

    assert "missing_relevant_contexts" not in citation_codes


@pytest.mark.parametrize(
    "invalid_k",
    [0, -1, -10],
)
def test_advisor_api_invalid_k(
    client,
    invalid_k,
):

    run_id = create_advisor_test_run(client)

    response = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={
            "k": invalid_k,
            "include_advice": True,
        },
    )

    assert response.status_code == 422


def test_advisor_api_missing_run(client):

    response = client.post(
        "/api/external-rag/runs/999999/evaluate",
        params={"include_advice": True},
    )

    assert response.status_code == 404


def test_advisor_api_invalid_boolean(client):

    run_id = create_advisor_test_run(client)

    response = client.post(
        f"/api/external-rag/runs/{run_id}/evaluate",
        params={"include_advice": "invalid"},
    )

    assert response.status_code == 422


def test_advisor_api_does_not_modify_traces(client):

    run_id = create_advisor_test_run(client)

    before = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    after = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    assert before == after


def test_advisor_api_no_unrequested_model_calls(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    def fail_if_called(*args, **kwargs):

        raise AssertionError(
            "Unrequested model evaluation was called"
        )

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        fail_if_called,
    )

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        fail_if_called,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
        include_semantic=False,
        include_faithfulness=False,
    )

    result = data["results"][0]

    assert result["metrics"][
        "semantic_similarity"
    ] is None

    assert result["metrics"][
        "faithfulness_score"
    ] is None

    assert result["evaluation_errors"] == []

    assert "improvement_plan" in result


def test_advisor_api_diagnosis_called_once(
    client,
    monkeypatch,
):

    from app.api import external_rag as api

    original_diagnosis = api.diagnose_external_trace

    calls = []

    def tracked_diagnosis(trace, metrics):

        calls.append(trace.id)

        return original_diagnosis(
            trace,
            metrics,
        )

    monkeypatch.setattr(
        api,
        "diagnose_external_trace",
        tracked_diagnosis,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    assert len(calls) == 1

    assert "diagnosis" in data["results"][0]

    assert "improvement_plan" in data["results"][0]


def test_advisor_api_preserves_existing_summaries(
    client,
):

    run_id = create_advisor_test_run(client)

    without_advice = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=False,
    )

    with_advice = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    assert without_advice["summary"] == (
        with_advice["summary"]
    )

    assert without_advice["faithfulness_summary"] == (
        with_advice["faithfulness_summary"]
    )

    assert without_advice["diagnosis_summary"] == (
        with_advice["diagnosis_summary"]
    )

    assert without_advice["results"][0]["metrics"] == (
        with_advice["results"][0]["metrics"]
    )


def test_advisor_api_not_called_when_disabled(
    client,
    monkeypatch,
):

    from app.api import external_rag as api

    def fail_if_called(*args, **kwargs):

        raise AssertionError(
            "Advisor was called while disabled"
        )

    monkeypatch.setattr(
        api,
        "generate_unified_improvement_plan",
        fail_if_called,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=False,
    )

    assert "improvement_plan" not in (
        data["results"][0]
    )

    assert "diagnosis" in data["results"][0]


def find_run_advisor_group(data, group_code):

    plan = data["run_improvement_plan"]

    for section in (
        "rag_improvements",
        "evaluator_improvements",
        "evaluation_improvements",
    ):

        for group in plan[section]:

            if group["group_code"] == group_code:

                return group

    raise AssertionError(
        f"Improvement group not found: {group_code}"
    )


def get_run_advisor_group_codes(data):

    plan = data["run_improvement_plan"]

    return {
        group["group_code"]
        for section in (
            "rag_improvements",
            "evaluator_improvements",
            "evaluation_improvements",
        )
        for group in plan[section]
    }


def evaluate_full_run_advisor(
    client,
    run_id,
    monkeypatch,
    **overrides,
):

    from app.services import (
        external_evaluation_service as service
    )

    monkeypatch.setattr(
        service,
        "semantic_similarity",
        lambda *args: 1.0,
    )

    params = {
        "include_semantic": True,
        "include_faithfulness": True,
        "include_diagnosis": True,
        "include_advice": True,
    }

    params.update(overrides)

    return evaluate_advisor_test_run(
        client,
        run_id,
        **params,
    )


@pytest.mark.parametrize(
    "diagnosis,advice",
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_run_advisor_api_feature_flags(
    client,
    diagnosis,
    advice,
):

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=diagnosis,
        include_advice=advice,
    )

    assert ("run_improvement_plan" in data) == advice

    assert ("diagnosis_summary" in data) == diagnosis

    for result in data["results"]:

        assert ("improvement_plan" in result) == advice

        assert ("diagnosis" in result) == diagnosis


def test_run_advisor_api_disabled_by_default(client):

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
    )

    assert data["include_advice"] is False

    assert "run_improvement_plan" not in data


def test_run_advisor_api_not_called_when_disabled(
    client,
    monkeypatch,
):

    from app.api import external_rag as api

    def fail_if_called(*args, **kwargs):

        raise AssertionError(
            "Run advisor must not execute when disabled"
        )

    monkeypatch.setattr(
        api,
        "generate_run_improvement_plan",
        fail_if_called,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=False,
        include_diagnosis=True,
    )

    assert "run_improvement_plan" not in data


def test_run_advisor_api_called_once(
    client,
    monkeypatch,
):

    from app.api import external_rag as api

    original = api.generate_run_improvement_plan

    calls = []

    def tracked_advisor(results):

        calls.append(len(results))

        return original(results)

    monkeypatch.setattr(
        api,
        "generate_run_improvement_plan",
        tracked_advisor,
    )

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="Question one"
            ),
            create_advisor_test_trace(
                question="Question two"
            ),
        ],
    )

    evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    assert calls == [2]


def test_run_advisor_api_complete_coverage(client):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question=f"Question {index}"
            )
            for index in range(5)
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    plan = data["run_improvement_plan"]

    assert plan["total_trace_count"] == 5
    assert plan["advised_trace_count"] == 5
    assert plan["missing_plan_count"] == 0
    assert plan["advice_coverage"] == 1.0


def test_run_advisor_api_healthy_run(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(monkeypatch)

    run_id = create_advisor_test_run(client)

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    plan = data["run_improvement_plan"]

    assert plan["total_recommendation_count"] == 0
    assert plan["unique_improvement_count"] == 0
    assert plan["affected_trace_count"] == 0
    assert plan["unaffected_advised_trace_count"] == 1

    assert plan["rag_improvements"] == []
    assert plan["evaluator_improvements"] == []
    assert plan["evaluation_improvements"] == []

    assert plan["requires_evaluator_review"] is False


def test_run_advisor_api_consolidates_citations(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="First citation question",
                citation_ids=["invalid-1"],
            ),
            create_advisor_test_trace(
                question="Second citation question",
                citation_ids=["invalid-2"],
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    group = find_run_advisor_group(
        data,
        "citation_validation",
    )

    assert group["affected_trace_count"] == 2
    assert group["affected_trace_rate"] == 1.0
    assert group["recommendation_count"] == 2
    assert group["priority"] == "high"
    assert group["evidence_count"] == 2


def test_run_advisor_api_citation_classification(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(monkeypatch)

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            )
        ],
    )

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    result = data["results"][0]

    assert result["diagnosis"]["failure_type"] == (
        "citation_failure"
    )

    assert result["diagnosis"]["detected_failure_types"] == [
        "citation_failure"
    ]

    assert data["run_improvement_plan"]["failure_types"] == {
        "citation_failure": 1
    }


def test_run_advisor_api_multiple_failure_categories(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                relevant_context_ids=["missing-doc"],
                citation_ids=["invalid-doc"],
            )
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    diagnosis = data["results"][0]["diagnosis"]

    assert diagnosis["failure_type"] == "retrieval_failure"

    assert set(diagnosis["detected_failure_types"]) == {
        "retrieval_failure",
        "citation_failure",
    }

    assert diagnosis["detected_failure_count"] == 2

    assert data["diagnosis_summary"][
        "multi_failure_trace_count"
    ] == 1

    codes = get_run_advisor_group_codes(data)

    assert "retrieval_coverage" in codes
    assert "citation_validation" in codes


def test_run_advisor_api_preserves_retrieval_sources(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                relevant_context_ids=["missing-doc"]
            )
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    group = find_run_advisor_group(
        data,
        "retrieval_coverage",
    )

    assert set(group["source_codes"]) == {
        "missing_relevant_contexts",
        "low_retrieval_recall",
    }

    assert group["recommendation_count"] == 1

    assert group["affected_trace_count"] == 1


def test_run_advisor_api_grounding_consolidation(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(
        monkeypatch,
        unsupported=True,
    )

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question=f"Attendance question {index}",
                generated_answer=(
                    "Attendance must be 75%. "
                    "Students must pay a penalty."
                ),
            )
            for index in range(3)
        ],
    )

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    group = find_run_advisor_group(
        data,
        "evidence_grounding",
    )

    assert group["affected_trace_count"] == 3
    assert group["affected_trace_rate"] == 1.0
    assert group["recommendation_count"] == 3
    assert group["priority"] == "high"

    assert set(group["source_codes"]) == {
        "unsupported_claim",
        "low_faithfulness",
    }

    assert len(group["suggested_prompts"]) == 1


def test_run_advisor_api_missing_context_not_execution_error(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            {
                "question": "What scholarships are available?",
                "generated_answer": "Scholarships are available.",
            }
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_diagnosis=True,
        include_advice=True,
    )

    plan = data["run_improvement_plan"]

    assert plan["requires_evaluator_review"] is False
    assert plan["evaluator_review_trace_count"] == 0
    assert plan["evaluator_affected_trace_count"] == 0

    assert plan["rag_improvements"] == []
    assert plan["evaluator_improvements"] == []

    assert get_run_advisor_group_codes(data) == {
        "evaluation_coverage"
    }

    individual = data["results"][0]["improvement_plan"]

    assert individual["missing_input_count"] == 1
    assert individual["execution_error_count"] == 0


def test_run_advisor_api_execution_failure(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    def failed_evaluator(**kwargs):

        raise service.FaithfulnessError(
            "Mock evaluator connection failed"
        )

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        failed_evaluator,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_faithfulness=True,
        include_advice=True,
    )

    plan = data["run_improvement_plan"]

    assert plan["requires_evaluator_review"] is True
    assert plan["evaluator_review_trace_count"] == 1
    assert plan["evaluator_affected_trace_count"] == 1

    group = find_run_advisor_group(
        data,
        "evaluator_execution",
    )

    assert group["component"] == "evaluator"
    assert group["priority"] == "high"
    assert group["affected_trace_count"] == 1

    assert plan["rag_improvements"] == []


def test_run_advisor_api_numerical_integrity_warning(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(
        monkeypatch,
        numerical_warning=True,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    plan = data["run_improvement_plan"]

    codes = get_run_advisor_group_codes(data)

    assert "numerical_integrity" in codes
    assert "evidence_grounding" not in codes
    assert "contradicted_claims" not in codes

    assert plan["requires_evaluator_review"] is True
    assert plan["evaluator_affected_trace_count"] == 1
    assert plan["rag_affected_trace_count"] == 0

    assert data["faithfulness_summary"][
        "diagnostic_mean"
    ] is None


def test_run_advisor_api_missing_integrity_audit(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(
        monkeypatch,
        missing_audit=True,
    )

    run_id = create_advisor_test_run(client)

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    codes = get_run_advisor_group_codes(data)

    assert "evaluator_integrity" in codes

    assert "evidence_grounding" not in codes

    assert data["run_improvement_plan"][
        "requires_evaluator_review"
    ] is True


def test_run_advisor_api_mixed_reliability(
    client,
    monkeypatch,
):

    from app.services import (
        external_evaluation_service as service
    )

    mock_advisor_faithfulness(monkeypatch)

    clean_evaluator = service.evaluate_contextual_faithfulness

    mock_advisor_faithfulness(
        monkeypatch,
        numerical_warning=True,
    )

    warning_evaluator = service.evaluate_contextual_faithfulness

    def mixed_evaluator(**kwargs):

        if kwargs["generated_answer"].startswith("Policy:"):

            return warning_evaluator(**kwargs)

        return clean_evaluator(**kwargs)

    monkeypatch.setattr(
        service,
        "evaluate_contextual_faithfulness",
        mixed_evaluator,
    )

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="Clean trace"
            ),
            create_advisor_test_trace(
                question="Warning trace",
                generated_answer=(
                    "Policy: Attendance must be 75%."
                ),
                reference_answer=(
                    "Policy: Attendance must be 75%."
                ),
            ),
        ],
    )

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    plan = data["run_improvement_plan"]

    warning_trace = next(
        result
        for result in data["results"]
        if result["question"] == "Warning trace"
    )

    assert plan["evaluator_review_trace_count"] == 1

    assert plan["evaluator_review_trace_ids"] == [
        warning_trace["trace_id"]
    ]

    assert plan["unaffected_advised_trace_count"] == 1

    assert plan["rag_affected_trace_count"] == 0

    assert data["faithfulness_summary"][
        "diagnostic_mean"
    ] == 1.0


def test_run_advisor_api_evidence_traceability(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="First question",
                citation_ids=["invalid-1"],
            ),
            create_advisor_test_trace(
                question="Second question",
                citation_ids=["invalid-2"],
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    group = find_run_advisor_group(
        data,
        "citation_validation",
    )

    results = {
        result["trace_id"]: result
        for result in data["results"]
    }

    assert set(group["affected_trace_ids"]) == set(results)

    for evidence in group["evidence"]:

        trace_id = evidence["trace_id"]

        assert trace_id in results

        assert evidence["question"] == (
            results[trace_id]["question"]
        )

        assert evidence["finding_code"] == (
            "invalid_citations"
        )

        assert evidence["evidence"][
            "invalid_citation_ids"
        ]


def test_run_advisor_api_validation_traceability(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="First question",
                citation_ids=["invalid-1"],
            ),
            create_advisor_test_trace(
                question="Second question",
                citation_ids=["invalid-2"],
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    group = find_run_advisor_group(
        data,
        "citation_validation",
    )

    checks = group["validation_checks"]

    assert len(checks) == 2

    assert {
        check["trace_id"]
        for check in checks
    } == set(group["affected_trace_ids"])

    for check in checks:

        assert check["metric"] == "citation_validity"

        assert check["current_value"] == 0.0

        assert check["target"] == 1.0


def test_run_advisor_api_affected_trace_rate(
    client,
    monkeypatch,
):

    mock_advisor_faithfulness(monkeypatch)

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="Invalid citation",
                citation_ids=["invalid-doc"],
            ),
            create_advisor_test_trace(
                question="Healthy question one"
            ),
            create_advisor_test_trace(
                question="Healthy question two"
            ),
            create_advisor_test_trace(
                question="Healthy question three"
            ),
        ],
    )

    data = evaluate_full_run_advisor(
        client,
        run_id,
        monkeypatch,
    )

    group = find_run_advisor_group(
        data,
        "citation_validation",
    )

    assert group["affected_trace_count"] == 1
    assert group["affected_trace_rate"] == 0.25
    assert group["advised_trace_rate"] == 0.25

    assert data["run_improvement_plan"][
        "unaffected_advised_trace_count"
    ] == 3


def test_run_advisor_api_priority_and_frequency_order(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                question="Citation question one",
                citation_ids=["invalid-1"],
            ),
            create_advisor_test_trace(
                question="Citation question two",
                citation_ids=["invalid-2"],
            ),
            create_advisor_test_trace(
                question="Retrieval question",
                relevant_context_ids=["missing-doc"],
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    groups = data["run_improvement_plan"][
        "rag_improvements"
    ]

    assert groups[0]["group_code"] == (
        "citation_validation"
    )

    assert groups[0]["affected_trace_count"] == 2

    assert groups[1]["group_code"] == (
        "retrieval_coverage"
    )

    priority_order = {
        "high": 0,
        "medium": 1,
        "low": 2,
    }

    expected = sorted(
        groups,
        key=lambda group: (
            priority_order[group["priority"]],
            -group["affected_trace_count"],
            group["group_code"],
            group["component"],
        ),
    )

    assert groups == expected


def test_run_advisor_api_recommendation_totals(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            ),
            create_advisor_test_trace(
                relevant_context_ids=["missing-doc"]
            ),
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    plan = data["run_improvement_plan"]

    individual_total = sum(
        result["improvement_plan"][
            "recommendation_count"
        ]
        for result in data["results"]
    )

    groups = (
        plan["rag_improvements"]
        + plan["evaluator_improvements"]
        + plan["evaluation_improvements"]
    )

    assert plan["total_recommendation_count"] == (
        individual_total
    )

    assert plan["unique_improvement_count"] == len(groups)

    assert sum(
        group["recommendation_count"]
        for group in groups
    ) == individual_total

    assert sum(
        plan["priority_counts"].values()
    ) == len(groups)


def test_run_advisor_api_missing_metrics_counted(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            {
                "question": "Question one",
                "generated_answer": "Answer one",
            },
            {
                "question": "Question two",
                "generated_answer": "Answer two",
            },
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_advice=True,
    )

    plan = data["run_improvement_plan"]

    counts = plan["unavailable_metric_counts"]

    assert counts["recall_at_k"] == 2
    assert counts["reciprocal_rank"] == 2
    assert counts["semantic_similarity"] == 2
    assert counts["faithfulness_score"] == 2

    assert plan["evaluation_affected_trace_count"] == 2

    assert plan["rag_affected_trace_count"] == 0

    assert plan["evaluator_affected_trace_count"] == 0


def test_run_advisor_api_failure_summary_consistency(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            ),
            create_advisor_test_trace(
                relevant_context_ids=["missing-doc"]
            ),
            {
                "question": "Unknown question",
                "generated_answer": "Unknown answer",
            },
        ],
    )

    data = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    assert data["run_improvement_plan"][
        "failure_types"
    ] == data["diagnosis_summary"]["failure_types"]


def test_run_advisor_api_preserves_metrics(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            ),
            create_advisor_test_trace(),
        ],
    )

    without_advice = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=False,
    )

    with_advice = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    for key in (
        "summary",
        "faithfulness_summary",
        "diagnosis_summary",
    ):

        assert without_advice[key] == with_advice[key]

    original_metrics = {
        result["trace_id"]: result["metrics"]
        for result in without_advice["results"]
    }

    advised_metrics = {
        result["trace_id"]: result["metrics"]
        for result in with_advice["results"]
    }

    assert original_metrics == advised_metrics


def test_run_advisor_api_does_not_modify_run(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            ),
            create_advisor_test_trace(),
        ],
    )

    before = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    after = client.get(
        f"/api/external-rag/runs/{run_id}"
    ).json()

    assert before == after


def test_run_advisor_api_repeatable_without_ai(
    client,
):

    run_id = create_advisor_test_run(
        client,
        [
            create_advisor_test_trace(
                citation_ids=["invalid-doc"]
            ),
            create_advisor_test_trace(
                relevant_context_ids=["missing-doc"]
            ),
        ],
    )

    first = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    second = evaluate_advisor_test_run(
        client,
        run_id,
        include_diagnosis=True,
        include_advice=True,
    )

    assert first["run_improvement_plan"] == (
        second["run_improvement_plan"]
    )
