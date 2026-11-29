
import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_db():
    with Session(test_engine) as session:
        yield session


def test_evaluation_workflow():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:
            project = client.post(
                "/api/projects/",
                json={"name": "Evaluation Test Project"},
            ).json()

            dataset = client.post(
                "/api/datasets/",
                json={
                    "project_id": project["id"],
                    "name": "Evaluation Test Dataset",
                },
            ).json()

            examples = [
                {
                    "question": "What is the attendance rule?",
                    "reference_answer": "75%",
                    "generated_answer": "65%",
                    "retrieved_contexts": [
                        {
                            "id": "doc-1",
                            "text": "Attendance must be 75%."
                        },
                        {
                            "id": "doc-2",
                            "text": "Library closes at 8 PM."
                        },
                    ],
                    "relevant_context_ids": ["doc-1"],
                    "citation_ids": ["doc-1"],
                }
            ]

            upload = client.post(
                f"/api/datasets/{dataset['id']}/import",
                files={
                    "file": (
                        "test.json",
                        json.dumps(examples),
                        "application/json",
                    )
                },
            )

            assert upload.status_code == 200

            response = client.post(
                "/api/evaluations/run",
                json={
                    "dataset_id": dataset["id"],
                    "k": 2,
                },
            )

            assert response.status_code == 201

            run = response.json()

            assert run["example_count"] == 1
            assert run["summary"]["precision_at_k"] == 0.5
            assert run["summary"]["recall_at_k"] == 1.0
            assert run["summary"]["reciprocal_rank"] == 1.0
            assert run["summary"]["exact_match"] == 0.0
            assert run["summary"]["citation_validity"] == 1.0

            details = client.get(
                f"/api/evaluations/{run['id']}"
            )

            assert details.status_code == 200
            assert len(details.json()["results"]) == 1

            delete_response = client.delete(
                f"/api/evaluations/{run['id']}"
            )

            assert delete_response.status_code == 204

            missing_response = client.get(
                f"/api/evaluations/{run['id']}"
            )

            assert missing_response.status_code == 404

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)


def test_empty_dataset_rejected():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:
            project = client.post(
                "/api/projects/",
                json={"name": "Empty Dataset Project"},
            ).json()

            dataset = client.post(
                "/api/datasets/",
                json={
                    "project_id": project["id"],
                    "name": "Empty Dataset",
                },
            ).json()

            response = client.post(
                "/api/evaluations/run",
                json={
                    "dataset_id": dataset["id"],
                    "k": 3,
                },
            )

            assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
