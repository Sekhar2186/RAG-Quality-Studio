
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


def test_dataset_workflow():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:

            project_response = client.post(
                "/api/projects/",
                json={
                    "name": "Test RAG Project",
                    "description": "Testing dataset APIs",
                },
            )

            assert project_response.status_code == 201

            project_id = project_response.json()["id"]

            dataset_response = client.post(
                "/api/datasets/",
                json={
                    "project_id": project_id,
                    "name": "Test Dataset",
                    "description": "Evaluation examples",
                },
            )

            assert dataset_response.status_code == 201

            dataset_id = dataset_response.json()["id"]

            examples = [
                {
                    "question": "What is the attendance requirement?",
                    "reference_answer": "75%",
                    "generated_answer": "65%",
                    "retrieved_contexts": [
                        {
                            "id": "policy-1",
                            "text": "Minimum attendance is 75%."
                        }
                    ],
                    "relevant_context_ids": ["policy-1"],
                    "citation_ids": ["policy-1"],
                }
            ]

            import_response = client.post(
                f"/api/datasets/{dataset_id}/import",
                files={
                    "file": (
                        "sample.json",
                        json.dumps(examples),
                        "application/json",
                    )
                },
            )

            assert import_response.status_code == 200
            assert import_response.json()["imported_count"] == 1

            get_response = client.get(
                f"/api/datasets/{dataset_id}"
            )

            assert get_response.status_code == 200

            data = get_response.json()

            assert len(data["examples"]) == 1
            assert data["examples"][0]["question"] == (
                "What is the attendance requirement?"
            )

            delete_response = client.delete(
                f"/api/datasets/{dataset_id}"
            )

            assert delete_response.status_code == 204

            missing_response = client.get(
                f"/api/datasets/{dataset_id}"
            )

            assert missing_response.status_code == 404

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)


def test_invalid_dataset_upload():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:

            project_response = client.post(
                "/api/projects/",
                json={"name": "Validation Project"},
            )

            project_id = project_response.json()["id"]

            dataset_response = client.post(
                "/api/datasets/",
                json={
                    "project_id": project_id,
                    "name": "Validation Dataset",
                },
            )

            dataset_id = dataset_response.json()["id"]

            response = client.post(
                f"/api/datasets/{dataset_id}/import",
                files={
                    "file": (
                        "invalid.json",
                        "not valid json",
                        "application/json",
                    )
                },
            )

            assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
