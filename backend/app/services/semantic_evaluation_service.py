
import numpy as np

from app.services.vector_service import get_embedding_model


def semantic_similarity(
    generated_answer: str,
    reference_answer: str,
) -> float | None:
    generated_answer = generated_answer.strip()
    reference_answer = reference_answer.strip()

    if not generated_answer or not reference_answer:
        return None

    model = get_embedding_model()

    vectors = model.encode(
        [generated_answer, reference_answer],
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    similarity = float(
        np.dot(vectors[0], vectors[1])
    )

    return round(
        max(0.0, min(1.0, similarity)),
        4,
    )
