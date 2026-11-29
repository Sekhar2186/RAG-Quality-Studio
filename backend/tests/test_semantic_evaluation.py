import numpy as np

from app.services import semantic_evaluation_service as service


class FakeEmbeddingModel:
    def encode(self, texts, **kwargs):
        mapping = {
            "Students need 75% attendance.": [1.0, 0.0],
            "A minimum attendance of 75% is required.": [0.8, 0.6],
            "The library closes at 8 PM.": [0.0, 1.0],
        }

        return np.array(
            [mapping[text] for text in texts],
            dtype=float,
        )


def test_semantic_similarity(monkeypatch):
    monkeypatch.setattr(
        service,
        "get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )

    score = service.semantic_similarity(
        "Students need 75% attendance.",
        "A minimum attendance of 75% is required.",
    )

    assert score == 0.8


def test_identical_answers(monkeypatch):
    monkeypatch.setattr(
        service,
        "get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )

    score = service.semantic_similarity(
        "The library closes at 8 PM.",
        "The library closes at 8 PM.",
    )

    assert score == 1.0


def test_empty_answer():
    assert service.semantic_similarity(
        "",
        "Students need 75% attendance.",
    ) is None
