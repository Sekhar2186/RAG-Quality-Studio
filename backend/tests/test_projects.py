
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


def test_project_crud():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:
            create_response = client.post(
                "/api/projects/",
                json={
                    "name": "University Helpdesk AI",
                    "description": "Initial test project",
                },
            )

            assert create_response.status_code == 201

            project = create_response.json()
            project_id = project["id"]

            assert project["name"] == "University Helpdesk AI"

            get_response = client.get(
                f"/api/projects/{project_id}"
            )

            assert get_response.status_code == 200

            list_response = client.get("/api/projects/")

            assert list_response.status_code == 200
            assert len(list_response.json()) == 1

            update_response = client.patch(
                f"/api/projects/{project_id}",
                json={"description": "Updated description"},
            )

            assert update_response.status_code == 200
            assert (
                update_response.json()["description"]
                == "Updated description"
            )

            delete_response = client.delete(
                f"/api/projects/{project_id}"
            )

            assert delete_response.status_code == 204

            missing_response = client.get(
                f"/api/projects/{project_id}"
            )

            assert missing_response.status_code == 404

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)


def test_project_validation():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:
            response = client.post(
                "/api/projects/",
                json={"name": ""},
            )

            assert response.status_code == 422

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
