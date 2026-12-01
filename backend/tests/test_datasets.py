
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


def create_count_test_project(client, name):
    response = client.post(
        "/api/projects/",
        json={"name": name},
    )

    assert response.status_code == 201

    return response.json()["id"]


def create_count_test_dataset(
    client,
    project_id,
    name,
):
    response = client.post(
        "/api/datasets/",
        json={
            "project_id": project_id,
            "name": name,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert type(data["example_count"]) is int
    assert data["example_count"] == 0

    return data["id"]


def import_count_test_examples(
    client,
    dataset_id,
    count,
    start=1,
):
    examples = [
        {
            "question": f"Question {index}",
            "reference_answer": f"Answer {index}",
            "generated_answer": "",
            "retrieved_contexts": [],
            "relevant_context_ids": [
                f"context-{index}"
            ],
            "citation_ids": [],
        }
        for index in range(start, start + count)
    ]

    response = client.post(
        f"/api/datasets/{dataset_id}/import",
        files={
            "file": (
                "benchmark.json",
                json.dumps(examples),
                "application/json",
            )
        },
    )

    assert response.status_code == 200

    assert (
        response.json()["imported_count"]
        == count
    )


def assert_dataset_example_count(
    client,
    dataset_id,
    expected_count,
):
    detail_response = client.get(
        f"/api/datasets/{dataset_id}"
    )

    assert detail_response.status_code == 200

    detail = detail_response.json()

    assert type(detail["example_count"]) is int

    assert (
        detail["example_count"]
        == expected_count
    )

    assert (
        len(detail["examples"])
        == expected_count
    )

    list_response = client.get(
        "/api/datasets/"
    )

    assert list_response.status_code == 200

    matching = [
        dataset
        for dataset in list_response.json()
        if dataset["id"] == dataset_id
    ]

    assert len(matching) == 1

    assert type(
        matching[0]["example_count"]
    ) is int

    assert (
        matching[0]["example_count"]
        == expected_count
    )


def test_empty_dataset_example_count():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            project_id = (
                create_count_test_project(
                    client,
                    "Empty Count Project",
                )
            )

            dataset_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Empty Benchmark",
                )
            )

            assert_dataset_example_count(
                client,
                dataset_id,
                0,
            )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )


def test_dataset_count_after_multiple_imports():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            project_id = (
                create_count_test_project(
                    client,
                    "Import Count Project",
                )
            )

            dataset_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Growing Benchmark",
                )
            )

            import_count_test_examples(
                client,
                dataset_id,
                count=3,
            )

            assert_dataset_example_count(
                client,
                dataset_id,
                3,
            )

            import_count_test_examples(
                client,
                dataset_id,
                count=2,
                start=4,
            )

            assert_dataset_example_count(
                client,
                dataset_id,
                5,
            )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )


def test_dataset_counts_are_independent():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            project_id = (
                create_count_test_project(
                    client,
                    "Independent Count Project",
                )
            )

            first_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "First Benchmark",
                )
            )

            second_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Second Benchmark",
                )
            )

            import_count_test_examples(
                client,
                first_id,
                count=3,
            )

            import_count_test_examples(
                client,
                second_id,
                count=1,
            )

            assert_dataset_example_count(
                client,
                first_id,
                3,
            )

            assert_dataset_example_count(
                client,
                second_id,
                1,
            )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )


def test_project_filtered_dataset_counts():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            first_project = (
                create_count_test_project(
                    client,
                    "First Count Project",
                )
            )

            second_project = (
                create_count_test_project(
                    client,
                    "Second Count Project",
                )
            )

            first_dataset = (
                create_count_test_dataset(
                    client,
                    first_project,
                    "First Project Benchmark",
                )
            )

            second_dataset = (
                create_count_test_dataset(
                    client,
                    second_project,
                    "Second Project Benchmark",
                )
            )

            import_count_test_examples(
                client,
                first_dataset,
                count=2,
            )

            import_count_test_examples(
                client,
                second_dataset,
                count=4,
            )

            for project_id, dataset_id, count in [
                (
                    first_project,
                    first_dataset,
                    2,
                ),
                (
                    second_project,
                    second_dataset,
                    4,
                ),
            ]:
                response = client.get(
                    "/api/datasets/",
                    params={
                        "project_id": project_id
                    },
                )

                assert response.status_code == 200

                datasets = response.json()

                assert len(datasets) == 1

                assert (
                    datasets[0]["id"]
                    == dataset_id
                )

                assert (
                    datasets[0]["example_count"]
                    == count
                )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )


def test_invalid_import_preserves_example_count():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            project_id = (
                create_count_test_project(
                    client,
                    "Invalid Import Count Project",
                )
            )

            dataset_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Protected Benchmark",
                )
            )

            import_count_test_examples(
                client,
                dataset_id,
                count=2,
            )

            response = client.post(
                f"/api/datasets/{dataset_id}/import",
                files={
                    "file": (
                        "invalid.json",
                        "invalid JSON",
                        "application/json",
                    )
                },
            )

            assert response.status_code == 422

            assert_dataset_example_count(
                client,
                dataset_id,
                2,
            )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )


def test_deleted_dataset_removed_from_count_listing():
    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:
        Base.metadata.create_all(
            bind=test_engine
        )

        with TestClient(app) as client:
            project_id = (
                create_count_test_project(
                    client,
                    "Deletion Count Project",
                )
            )

            first_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Removable Benchmark",
                )
            )

            second_id = (
                create_count_test_dataset(
                    client,
                    project_id,
                    "Remaining Benchmark",
                )
            )

            import_count_test_examples(
                client,
                first_id,
                count=3,
            )

            import_count_test_examples(
                client,
                second_id,
                count=2,
            )

            response = client.delete(
                f"/api/datasets/{first_id}"
            )

            assert response.status_code == 204

            missing = client.get(
                f"/api/datasets/{first_id}"
            )

            assert missing.status_code == 404

            listing = client.get(
                "/api/datasets/",
                params={
                    "project_id": project_id
                },
            )

            assert listing.status_code == 200

            datasets = listing.json()

            assert len(datasets) == 1

            assert datasets[0]["id"] == second_id

            assert (
                datasets[0]["example_count"]
                == 2
            )

            assert_dataset_example_count(
                client,
                second_id,
                2,
            )

    finally:
        app.dependency_overrides.clear()

        Base.metadata.drop_all(
            bind=test_engine
        )
