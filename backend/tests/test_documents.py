
import io

import fitz

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app

from app.services.document_service import (
    chunk_text,
    extract_text,
)


test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_db():
    with Session(test_engine) as session:
        yield session


def test_chunking():
    text = "University attendance policy. " * 100

    chunks = chunk_text(
        text,
        chunk_size=100,
        overlap=20,
    )

    assert len(chunks) > 1

    for chunk in chunks:
        assert chunk["text"] == text[
            chunk["start_char"]:chunk["end_char"]
        ]
        assert len(chunk["text"]) <= 100


def test_extract_txt():
    content = b"Minimum attendance is 75%."

    text = extract_text("policy.txt", content)

    assert text == "Minimum attendance is 75%."


def test_extract_pdf():
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "University library closes at 8 PM.",
    )

    content = document.tobytes()
    document.close()

    text = extract_text("policy.pdf", content)

    assert "library closes at 8 PM" in text


def test_document_api():
    app.dependency_overrides[get_db] = override_get_db

    try:
        Base.metadata.create_all(bind=test_engine)

        with TestClient(app) as client:
            project_response = client.post(
                "/api/projects/",
                json={
                    "name": "Document Test Project",
                },
            )

            assert project_response.status_code == 201

            project_id = project_response.json()["id"]

            upload = client.post(
                f"/api/documents/upload?project_id={project_id}",
                files={
                    "file": (
                        "policy.txt",
                        b"Students must maintain 75% attendance.",
                        "text/plain",
                    )
                },
            )

            assert upload.status_code == 201

            data = upload.json()

            assert data["chunk_count"] == 1
            assert len(data["chunks"]) == 1

            document_id = data["id"]

            duplicate = client.post(
                f"/api/documents/upload?project_id={project_id}",
                files={
                    "file": (
                        "policy.txt",
                        b"Students must maintain 75% attendance.",
                        "text/plain",
                    )
                },
            )

            assert duplicate.status_code == 409

            details = client.get(
                f"/api/documents/{document_id}"
            )

            assert details.status_code == 200

            deleted = client.delete(
                f"/api/documents/{document_id}"
            )

            assert deleted.status_code == 204

            missing = client.get(
                f"/api/documents/{document_id}"
            )

            assert missing.status_code == 404

    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
