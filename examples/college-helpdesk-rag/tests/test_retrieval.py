
import json
import math

import pytest

from retrieval import (
    Document,
    RetrievedDocument,
    TfidfRetriever,
    load_knowledge_base,
)


@pytest.fixture(scope="module")
def retriever():
    return TfidfRetriever()


def test_knowledge_base_document_count():

    documents = load_knowledge_base()

    assert len(documents) == 15


def test_unique_document_ids():

    documents = load_knowledge_base()

    ids = [document.id for document in documents]

    assert len(ids) == len(set(ids))


def test_document_types():

    documents = load_knowledge_base()

    assert all(
        isinstance(document, Document)
        for document in documents
    )


def test_required_evidence_ids():

    documents = load_knowledge_base()

    ids = {document.id for document in documents}

    assert {
        "attendance_policy",
        "library_policy",
        "graduation_policy",
    }.issubset(ids)


def test_missing_knowledge_base(tmp_path):

    with pytest.raises(FileNotFoundError):

        load_knowledge_base(
            tmp_path / "missing.json"
        )


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        None,
        "invalid",
        [123],
        [{"id": "test"}],
        [
            {
                "id": "",
                "title": "Title",
                "category": "Category",
                "text": "Evidence",
            }
        ],
        [
            {
                "id": "test",
                "title": "Title",
                "category": "Category",
                "text": "   ",
            }
        ],
    ],
)
def test_invalid_knowledge_base(
    tmp_path,
    payload,
):

    path = tmp_path / "invalid.json"

    path.write_text(
        json.dumps(payload),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):

        load_knowledge_base(path)


def test_duplicate_document_ids(tmp_path):

    document = {
        "id": "duplicate",
        "title": "Title",
        "category": "Category",
        "text": "Evidence",
    }

    path = tmp_path / "duplicate.json"

    path.write_text(
        json.dumps([document, document]),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate document ID",
    ):

        load_knowledge_base(path)


def test_invalid_json(tmp_path):

    path = tmp_path / "invalid.json"

    path.write_text(
        "not valid json",
        encoding="utf-8",
    )

    with pytest.raises(json.JSONDecodeError):

        load_knowledge_base(path)


def test_retriever_document_count(retriever):

    assert retriever.document_count == 15


@pytest.mark.parametrize(
    "question, expected_id",
    [
        (
            "What is the minimum attendance requirement?",
            "attendance_policy",
        ),
        (
            "What are the library opening hours?",
            "library_policy",
        ),
        (
            "How many credits are required for graduation?",
            "graduation_policy",
        ),
        (
            "How many books can I borrow from the library?",
            "library_borrowing_policy",
        ),
        (
            "What is the merit scholarship eligibility?",
            "scholarship_policy",
        ),
    ],
)
def test_expected_top_ranked_document(
    retriever,
    question,
    expected_id,
):

    results = retriever.retrieve(
        question,
        top_k=3,
    )

    assert results
    assert results[0].id == expected_id


@pytest.mark.parametrize(
    "top_k",
    [1, 2, 3, 5, 15, 100],
)
def test_top_k_limit(
    retriever,
    top_k,
):

    results = retriever.retrieve(
        "Students academic requirements",
        top_k=top_k,
    )

    assert results

    assert len(results) <= min(
        top_k,
        retriever.document_count,
    )


def test_ranked_scores(retriever):

    results = retriever.retrieve(
        "Students academic requirements",
        top_k=10,
    )

    scores = [
        result.score
        for result in results
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )


def test_valid_score_range(retriever):

    results = retriever.retrieve(
        "Students academic requirements",
        top_k=15,
    )

    assert results

    assert all(
        math.isfinite(result.score)
        and 0.0 < result.score <= 1.0
        for result in results
    )


def test_unique_retrieved_ids(retriever):

    results = retriever.retrieve(
        "Students academic requirements",
        top_k=15,
    )

    ids = [result.id for result in results]

    assert len(ids) == len(set(ids))


def test_unknown_vocabulary(retriever):

    results = retriever.retrieve(
        "quantum entanglement astrophysics",
    )

    assert results == []


def test_stop_words_only(retriever):

    results = retriever.retrieve(
        "the and is",
    )

    assert results == []


def test_case_insensitive_retrieval(retriever):

    lower = retriever.retrieve(
        "minimum attendance requirement",
    )

    upper = retriever.retrieve(
        "MINIMUM ATTENDANCE REQUIREMENT",
    )

    assert lower == upper


def test_deterministic_retrieval(retriever):

    first = retriever.retrieve(
        "library opening hours",
    )

    second = retriever.retrieve(
        "library opening hours",
    )

    assert first == second


def test_minimum_score_filter(retriever):

    results = retriever.retrieve(
        "library opening hours",
        top_k=15,
        min_score=0.1,
    )

    assert all(
        result.score >= 0.1
        for result in results
    )


def test_strict_score_filter(retriever):

    results = retriever.retrieve(
        "library opening hours",
        top_k=15,
        min_score=1.0,
    )

    assert all(
        result.score == 1.0
        for result in results
    )


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        None,
        123,
        "a" * 10001,
    ],
)
def test_invalid_questions(
    retriever,
    question,
):

    with pytest.raises(ValueError):

        retriever.retrieve(question)


@pytest.mark.parametrize(
    "top_k",
    [
        0,
        -1,
        101,
        1.5,
        True,
        "3",
        None,
    ],
)
def test_invalid_top_k(
    retriever,
    top_k,
):

    with pytest.raises(ValueError):

        retriever.retrieve(
            "attendance",
            top_k=top_k,
        )


@pytest.mark.parametrize(
    "min_score",
    [
        -0.1,
        1.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        "0.1",
        None,
    ],
)
def test_invalid_minimum_score(
    retriever,
    min_score,
):

    with pytest.raises(ValueError):

        retriever.retrieve(
            "attendance",
            min_score=min_score,
        )


def test_retrieved_document_serialization(
    retriever,
):

    results = retriever.retrieve(
        "minimum attendance",
        top_k=1,
    )

    assert len(results) == 1

    result = results[0]

    assert isinstance(
        result,
        RetrievedDocument,
    )

    payload = result.to_dict()

    assert set(payload) == {
        "id",
        "title",
        "category",
        "text",
        "score",
    }

    assert payload["id"] == result.id
    assert payload["text"] == result.text
    assert payload["score"] == result.score

    json.dumps(
        payload,
        allow_nan=False,
    )


def test_original_evidence_preserved(retriever):

    documents = {
        document.id: document
        for document in retriever.documents
    }

    results = retriever.retrieve(
        "minimum attendance requirement",
    )

    assert results

    for result in results:

        original = documents[result.id]

        assert result.text == original.text
        assert result.title == original.title
        assert result.category == original.category
