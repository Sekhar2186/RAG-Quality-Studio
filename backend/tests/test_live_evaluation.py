
from types import SimpleNamespace

from app.services import live_evaluation_service as service


def test_live_evaluation_without_relevance_labels(
    monkeypatch,
):
    example = SimpleNamespace(
        id=1,
        question="What is the attendance requirement?",
        reference_answer="Students need 75% attendance.",
    )

    class FakeVectorService:
        def search(self, project_id, question, top_k):
            return [
                {
                    "vector_id": "chunk_101",
                    "chunk_id": 101,
                    "document_id": 1,
                    "chunk_index": 0,
                    "text": "Students need 75% attendance.",
                    "similarity": 0.9,
                }
            ]

    monkeypatch.setattr(
        service,
        "generate_with_ollama",
        lambda prompt: {
            "answer": (
                "Students need 75% attendance "
                "[chunk_101]."
            ),
            "model": "qwen2.5:1.5b",
        },
    )

    result = service.evaluate_live_question(
        example=example,
        project_id=1,
        k=3,
        vector_service=FakeVectorService(),
    )

    assert result["precision_at_k"] is None
    assert result["recall_at_k"] is None
    assert result["reciprocal_rank"] is None

    assert result["citation_validity"] == 1.0
    assert result["citation_ids"] == ["chunk_101"]
    assert result["generated_answer"].startswith(
        "Students need 75%"
    )


def test_live_evaluation_with_relevance_labels(
    monkeypatch,
):
    example = SimpleNamespace(
        id=2,
        question="When does the library close?",
        reference_answer="The library closes at 8 PM.",
    )

    class FakeVectorService:
        def search(self, project_id, question, top_k):
            return [
                {
                    "vector_id": "chunk_201",
                    "chunk_id": 201,
                    "document_id": 2,
                    "chunk_index": 0,
                    "text": "The library closes at 8 PM.",
                    "similarity": 0.95,
                },
                {
                    "vector_id": "chunk_202",
                    "chunk_id": 202,
                    "document_id": 2,
                    "chunk_index": 1,
                    "text": "Hostel registration details.",
                    "similarity": 0.3,
                },
            ]

    monkeypatch.setattr(
        service,
        "generate_with_ollama",
        lambda prompt: {
            "answer": (
                "The library closes at 8 PM [chunk_201]."
            ),
            "model": "qwen2.5:1.5b",
        },
    )

    result = service.evaluate_live_question(
        example=example,
        project_id=1,
        k=2,
        vector_service=FakeVectorService(),
        relevant_ids=["chunk_201"],
    )

    assert result["precision_at_k"] == 0.5
    assert result["recall_at_k"] == 1.0
    assert result["reciprocal_rank"] == 1.0
    assert result["citation_validity"] == 1.0


def test_invalid_citation_is_detected(monkeypatch):
    example = SimpleNamespace(
        id=3,
        question="What documents are needed?",
        reference_answer="An income certificate.",
    )

    class FakeVectorService:
        def search(self, project_id, question, top_k):
            return [
                {
                    "vector_id": "chunk_301",
                    "chunk_id": 301,
                    "document_id": 3,
                    "chunk_index": 0,
                    "text": "An income certificate is required.",
                    "similarity": 0.8,
                }
            ]

    monkeypatch.setattr(
        service,
        "generate_with_ollama",
        lambda prompt: {
            "answer": (
                "An income certificate is required "
                "[chunk_999]."
            ),
            "model": "qwen2.5:1.5b",
        },
    )

    result = service.evaluate_live_question(
        example=example,
        project_id=1,
        k=3,
        vector_service=FakeVectorService(),
    )

    assert result["citation_ids"] == ["chunk_999"]
    assert result["citation_validity"] == 0.0
