
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.api import rag as rag_api
from app.services.rag_service import build_prompt


def test_build_prompt():
    chunks = [
        {
            "vector_id": "chunk_10",
            "text": "Attendance must be at least 75%.",
        }
    ]

    prompt = build_prompt(
        "What is the attendance requirement?",
        chunks,
    )

    assert "chunk_10" in prompt
    assert "75%" in prompt
    assert "ONLY" in prompt
    assert "What is the attendance requirement?" in prompt


def test_rag_answer(monkeypatch):
    class FakeDatabase:
        def get(self, model, project_id):
            return SimpleNamespace(id=project_id)

    class FakeVectorService:
        def search(self, project_id, question, top_k):
            return [
                {
                    "vector_id": "chunk_101",
                    "chunk_id": 101,
                    "document_id": 1,
                    "chunk_index": 0,
                    "text": "Students need 75% attendance.",
                    "similarity": 0.91,
                }
            ]

    def fake_generate(prompt):
        assert "chunk_101" in prompt

        return {
            "answer": (
                "Students must maintain 75% attendance "
                "[chunk_101]."
            ),
            "model": "qwen2.5:1.5b",
        }

    from app.db.database import get_db

    def override_db():
        yield FakeDatabase()

    app.dependency_overrides[get_db] = override_db

    monkeypatch.setattr(
        rag_api,
        "VectorService",
        FakeVectorService,
    )

    monkeypatch.setattr(
        rag_api,
        "generate_with_ollama",
        fake_generate,
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/rag/ask",
                json={
                    "project_id": 1,
                    "question": (
                        "What attendance is required?"
                    ),
                    "top_k": 3,
                },
            )

        assert response.status_code == 200

        data = response.json()

        assert "75%" in data["answer"]
        assert data["citation_ids"] == ["chunk_101"]
        assert data["retrieved_count"] == 1
        assert data["model"] == "qwen2.5:1.5b"

    finally:
        app.dependency_overrides.clear()


def test_invalid_rag_request():
    with TestClient(app) as client:
        response = client.post(
            "/api/rag/ask",
            json={
                "project_id": 1,
                "question": "",
                "top_k": 0,
            },
        )

    assert response.status_code == 422
