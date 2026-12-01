
import json
import math
from pathlib import Path
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


BASE_DIR = Path(__file__).resolve().parent

DEFAULT_KNOWLEDGE_BASE = (
    BASE_DIR / "data" / "knowledge_base.json"
)


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    category: str
    text: str


@dataclass(frozen=True)
class RetrievedDocument:
    id: str
    title: str
    category: str
    text: str
    score: float

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "text": self.text,
            "score": self.score,
        }


def load_knowledge_base(
    path: Path | str = DEFAULT_KNOWLEDGE_BASE,
) -> list[Document]:

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Knowledge base not found: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        payload = json.load(file)

    if not isinstance(payload, list) or not payload:
        raise ValueError(
            "Knowledge base must be a non-empty list"
        )

    required_fields = {
        "id",
        "title",
        "category",
        "text",
    }

    documents = []
    seen_ids = set()

    for index, item in enumerate(payload):

        if not isinstance(item, dict):
            raise ValueError(
                f"Invalid document at index {index}"
            )

        if not required_fields.issubset(item):
            raise ValueError(
                f"Missing document fields at index {index}"
            )

        for field in required_fields:

            if (
                not isinstance(item[field], str)
                or not item[field].strip()
            ):
                raise ValueError(
                    f"Invalid field '{field}' "
                    f"at document index {index}"
                )

        document_id = item["id"].strip()

        if document_id in seen_ids:
            raise ValueError(
                f"Duplicate document ID: {document_id}"
            )

        seen_ids.add(document_id)

        documents.append(
            Document(
                id=document_id,
                title=item["title"].strip(),
                category=item["category"].strip(),
                text=item["text"].strip(),
            )
        )

    return documents


class TfidfRetriever:

    def __init__(
        self,
        knowledge_base_path: Path | str = (
            DEFAULT_KNOWLEDGE_BASE
        ),
    ):

        self.documents = tuple(
            load_knowledge_base(
                knowledge_base_path
            )
        )

        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
            norm="l2",
        )

        corpus = [
            f"{document.title} {document.text}"
            for document in self.documents
        ]

        self.document_matrix = (
            self.vectorizer.fit_transform(corpus)
        )

    @property
    def document_count(self) -> int:
        return len(self.documents)

    def retrieve(
        self,
        question: str,
        top_k: int = 3,
        min_score: float = 0.0,
    ) -> list[RetrievedDocument]:

        if (
            not isinstance(question, str)
            or not question.strip()
        ):
            raise ValueError(
                "Question must be a non-empty string"
            )

        question = question.strip()

        if len(question) > 10000:
            raise ValueError(
                "Question exceeds maximum length"
            )

        if (
            type(top_k) is not int
            or not 1 <= top_k <= 100
        ):
            raise ValueError(
                "top_k must be an integer from 1 to 100"
            )

        if (
            isinstance(min_score, bool)
            or not isinstance(min_score, (int, float))
            or not math.isfinite(min_score)
            or not 0.0 <= min_score <= 1.0
        ):
            raise ValueError(
                "min_score must be between 0 and 1"
            )

        question_vector = (
            self.vectorizer.transform([question])
        )

        if question_vector.nnz == 0:
            return []

        similarities = cosine_similarity(
            question_vector,
            self.document_matrix,
        ).ravel()

        ranked_indices = sorted(
            range(len(self.documents)),
            key=lambda index: (
                -float(similarities[index]),
                self.documents[index].id,
            ),
        )

        results = []

        for index in ranked_indices:

            score = min(
                1.0,
                max(
                    0.0,
                    float(similarities[index]),
                ),
            )

            if score <= 0.0 or score < min_score:
                continue

            document = self.documents[index]

            results.append(
                RetrievedDocument(
                    id=document.id,
                    title=document.title,
                    category=document.category,
                    text=document.text,
                    score=score,
                )
            )

            if len(results) >= top_k:
                break

        return results
