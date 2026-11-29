
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app
from app.db.database import get_db
from app.models.project import Project
from app.models.dataset import EvaluationDataset
from app.models.live_evaluation import LiveEvaluationRun
from app.services.optimization_service import (
    compare_live_runs,
)
from app.services.report_service import (
    generate_optimization_report,
)


def make_run(run_id, k, precision):
    return SimpleNamespace(
        id=run_id,
        dataset_id=1,
        project_id=1,
        model="qwen2.5:1.5b",
        k=k,
        example_count=3,
        summary={
            "precision_at_k": precision,
            "recall_at_k": 1.0,
            "reciprocal_rank": 1.0,
            "exact_match": 0.0,
            "citation_validity": 1.0,
            "semantic_similarity": 0.8467,
            "faithfulness_score": 1.0,
        },
    )


def sample_runs():
    return [
        make_run(6, 1, 1.0),
        make_run(5, 3, 0.3333),
        make_run(7, 5, 0.2),
    ]


def extract_pdf_text(pdf_bytes):
    reader = PdfReader(BytesIO(pdf_bytes))
    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )


def test_report_generates_valid_pdf():
    comparison = compare_live_runs(sample_runs())

    pdf = generate_optimization_report(
        comparison,
        "University Helpdesk Benchmark v1",
        "University Helpdesk AI",
    )

    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000
    assert len(PdfReader(BytesIO(pdf)).pages) >= 1


def test_report_contains_project_information():
    comparison = compare_live_runs(sample_runs())

    pdf = generate_optimization_report(
        comparison,
        "University Helpdesk Benchmark v1",
        "University Helpdesk AI",
    )

    text = extract_pdf_text(pdf)

    assert "RAG Quality Studio" in text
    assert "University Helpdesk AI" in text
    assert "University Helpdesk Benchmark v1" in text


def test_report_contains_top_k_results():
    comparison = compare_live_runs(sample_runs())

    pdf = generate_optimization_report(
        comparison,
        "University Helpdesk Benchmark v1",
        "University Helpdesk AI",
    )

    text = extract_pdf_text(pdf)

    assert "96.2%" in text
    assert "89.5%" in text
    assert "88.2%" in text


def test_report_contains_recommendation():
    comparison = compare_live_runs(sample_runs())

    pdf = generate_optimization_report(
        comparison,
        "University Helpdesk Benchmark v1",
        "University Helpdesk AI",
    )

    text = extract_pdf_text(pdf)

    assert "Provisional best configuration" in text
    assert "Top-K = 1" in text


def test_report_handles_incomplete_metrics():
    runs = sample_runs()
    runs[0].summary["semantic_similarity"] = None

    comparison = compare_live_runs(runs)

    pdf = generate_optimization_report(
        comparison,
        "University Helpdesk Benchmark v1",
        "University Helpdesk AI",
    )

    text = extract_pdf_text(pdf)

    assert "No recommendation was generated" in text
    assert "Some runs have missing advanced metrics" in text


def test_report_endpoint_download():
    runs = sample_runs()

    dataset = SimpleNamespace(
        id=1,
        project_id=1,
        name="University Helpdesk Benchmark v1",
    )

    project = SimpleNamespace(
        id=1,
        name="University Helpdesk AI",
    )

    class FakeScalars:
        def all(self):
            return runs

    class FakeSession:
        def scalars(self, statement):
            return FakeScalars()

        def get(self, model, identifier):
            if model is EvaluationDataset:
                return dataset

            if model is Project:
                return project

            return None

    def override_db():
        yield FakeSession()

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/optimization/report",
                params=[
                    ("dataset_id", "1"),
                    ("run_ids", "6"),
                    ("run_ids", "5"),
                    ("run_ids", "7"),
                ],
            )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith(
            "application/pdf"
        )
        assert response.content.startswith(b"%PDF")
        assert (
            "attachment"
            in response.headers["content-disposition"]
        )
    finally:
        app.dependency_overrides.clear()
