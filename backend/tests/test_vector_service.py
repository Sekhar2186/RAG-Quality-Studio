
from types import SimpleNamespace

from app.services.vector_service import VectorService


def test_vector_index_and_search(
    tmp_path,
    monkeypatch,
):
    service = VectorService(
        persist_directory=tmp_path / "vectors"
    )

    def fake_embeddings(texts):
        vectors = []

        for text in texts:
            lowered = text.lower()

            if "attendance" in lowered:
                vectors.append([1.0, 0.0, 0.0])

            elif "library" in lowered:
                vectors.append([0.0, 1.0, 0.0])

            elif "scholarship" in lowered:
                vectors.append([0.0, 0.0, 1.0])

            else:
                vectors.append([0.5, 0.5, 0.5])

        return vectors

    monkeypatch.setattr(
        service,
        "embed_texts",
        fake_embeddings,
    )

    chunks = [
        SimpleNamespace(
            id=101,
            document_id=10,
            chunk_index=0,
            text="Attendance requirement is 75 percent.",
        ),
        SimpleNamespace(
            id=102,
            document_id=10,
            chunk_index=1,
            text="The university library closes at 8 PM.",
        ),
        SimpleNamespace(
            id=103,
            document_id=10,
            chunk_index=2,
            text="Scholarship applications need an income certificate.",
        ),
    ]

    count = service.index_chunks(
        project_id=1,
        chunks=chunks,
    )

    assert count == 3
    assert service.count() == 3

    results = service.search(
        project_id=1,
        question="What is the attendance requirement?",
        top_k=2,
    )

    assert len(results) == 2
    assert results[0]["chunk_id"] == 101
    assert results[0]["similarity"] > 0.99

    service.index_chunks(
        project_id=1,
        chunks=chunks,
    )

    assert service.count() == 3


def test_project_isolation(
    tmp_path,
    monkeypatch,
):
    service = VectorService(
        persist_directory=tmp_path / "vectors"
    )

    monkeypatch.setattr(
        service,
        "embed_texts",
        lambda texts: [
            [1.0, 0.0, 0.0]
            for _ in texts
        ],
    )

    service.index_chunks(
        project_id=1,
        chunks=[
            SimpleNamespace(
                id=201,
                document_id=20,
                chunk_index=0,
                text="Project one attendance policy",
            )
        ],
    )

    service.index_chunks(
        project_id=2,
        chunks=[
            SimpleNamespace(
                id=202,
                document_id=21,
                chunk_index=0,
                text="Project two attendance policy",
            )
        ],
    )

    results = service.search(
        project_id=1,
        question="attendance",
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["chunk_id"] == 201


def test_delete_document_vectors(
    tmp_path,
    monkeypatch,
):
    service = VectorService(
        persist_directory=tmp_path / "vectors"
    )

    monkeypatch.setattr(
        service,
        "embed_texts",
        lambda texts: [
            [1.0, 0.0, 0.0]
            for _ in texts
        ],
    )

    service.index_chunks(
        project_id=1,
        chunks=[
            SimpleNamespace(
                id=301,
                document_id=30,
                chunk_index=0,
                text="Test document",
            )
        ],
    )

    assert service.count() == 1

    service.delete_document(30)

    assert service.count() == 0
