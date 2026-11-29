import csv
import json
from io import StringIO

import fitz
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.assessment_report import AssessmentReport

from app.services.assessment_snapshot_service import (
    save_assessment_snapshot,
)

from app.services.assessment_export_service import (
    export_report_json,
    export_report_csv,
    safe_csv_value,
    flatten_payload,
)

from app.services.assessment_pdf_service import (
    generate_assessment_pdf,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")

    AssessmentReport.__table__.create(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


@pytest.fixture
def report(db):
    return save_assessment_snapshot(
        db,
        "evaluation",
        {
            "project_id": 3,
            "run_id": 4,
            "source_name": "College Chatbot",
            "trace_count": 1,
            "k": 3,
            "summary": {
                "recall_at_k": {
                    "mean": 0.5,
                    "evaluated_count": 1,
                    "total_count": 1,
                },
                "faithfulness_score": {
                    "mean": None,
                    "evaluated_count": 0,
                    "total_count": 1,
                },
            },
            "faithfulness_summary": {
                "raw_mean": None,
                "diagnostic_mean": None,
            },
            "results": [
                {
                    "trace_id": 1,
                    "question": "What is RAG?",
                    "metrics": {
                        "recall_at_k": 0.5,
                        "faithfulness_score": None,
                    },
                }
            ],
        },
    )


def test_json_export(report):
    result = json.loads(
        export_report_json(report)
    )

    assert result["integrity_verified"] is True
    assert result["assessment"] == report.payload
    assert result["metadata"]["id"] == report.id


def test_json_preserves_null(report):
    result = json.loads(
        export_report_json(report)
    )

    assert result["assessment"]["summary"][
        "faithfulness_score"
    ]["mean"] is None


def test_csv_export(report):
    content = export_report_csv(
        report
    ).decode("utf-8-sig")

    rows = list(
        csv.DictReader(StringIO(content))
    )

    assert rows
    assert all(
        row["Report ID"] == str(report.id)
        for row in rows
    )


def test_csv_missing_value(report):
    content = export_report_csv(
        report
    ).decode("utf-8-sig")

    assert "Not evaluated" in content


@pytest.mark.parametrize(
    "value",
    [
        "=1+1",
        "+SUM(A1:A2)",
        "-1+2",
        "@SUM(A1:A2)",
        "  =1+1",
        "\t=1+1",
        "\n=1+1",
    ],
)
def test_csv_formula_protection(value):
    assert safe_csv_value(value).startswith("'")


def test_csv_numeric_negative_preserved():
    assert safe_csv_value(-0.5) == -0.5


def test_csv_zero_preserved():
    assert safe_csv_value(0) == 0


def test_flatten_nested_data():
    result = dict(
        flatten_payload({
            "metrics": {
                "recall": 0.5,
            },
            "results": [
                {"score": None},
            ],
        })
    )

    assert result["/metrics/recall"] == 0.5
    assert result["/results/0/score"] is None


def test_flatten_escapes_paths():
    result = dict(
        flatten_payload({
            "a/b": 1,
            "a~b": 2,
        })
    )

    assert result["/a~1b"] == 1
    assert result["/a~0b"] == 2


def test_pdf_signature(report):
    content = generate_assessment_pdf(report)

    assert content.startswith(b"%PDF-")
    assert len(content) > 1000


def test_pdf_content(report):
    content = generate_assessment_pdf(report)

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as document:

        text = "\n".join(
            page.get_text()
            for page in document
        )

    assert "RAG Quality Studio" in text
    assert "50.00%" in text
    assert "Not evaluated" in text
    assert "Faithfulness reliability" in text


@pytest.mark.parametrize(
    "exporter",
    [
        export_report_json,
        export_report_csv,
        generate_assessment_pdf,
    ],
)
def test_corrupted_report_export_rejected(
    report,
    exporter,
):
    report.payload = {
        **report.payload,
        "trace_count": 999,
    }

    with pytest.raises(ValueError):
        exporter(report)


def test_comparison_pdf(db):
    report = save_assessment_snapshot(
        db,
        "comparison",
        {
            "project_id": 3,
            "baseline_run_id": 4,
            "optimized_run_id": 5,
            "matching": {
                "matched_count": 6,
            },
            "metric_comparison": {
                "summary": {
                    "metrics": {
                        "recall_at_k": {
                            "baseline_mean": 0.5,
                            "optimized_mean": 1.0,
                            "direction": "improved",
                        }
                    }
                }
            },
            "failure_resolution": {},
            "recommendation_validation": {},
            "optimization_verdict": {
                "verdict": "improved",
                "explanation": "Recall improved.",
            },
        },
    )

    content = generate_assessment_pdf(report)

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as document:
        text = "\n".join(
            page.get_text()
            for page in document
        )

    assert "Improved" in text
    assert "50.00%" in text
    assert "100.00%" in text


def test_readiness_pdf(db):
    report = save_assessment_snapshot(
        db,
        "readiness",
        {
            "project_id": 3,
            "run_id": 5,
            "policy": {
                "policy_name": "Demo Policy",
            },
            "quality_gates": {
                "gates": [
                    {
                        "metric": "recall_at_k",
                        "threshold": 0.9,
                        "actual_mean": 1.0,
                        "coverage": 1.0,
                        "status": "passed",
                    }
                ]
            },
            "evidence_sufficiency": {},
            "risk_assessment": {},
            "verdict": {
                "readiness_verdict": (
                    "conditionally_ready"
                ),
                "human_review_verified": False,
                "deployment_authorized": False,
                "production_safety_certified": False,
            },
        },
    )

    content = generate_assessment_pdf(report)

    with fitz.open(
        stream=content,
        filetype="pdf",
    ) as document:
        text = "\n".join(
            page.get_text()
            for page in document
        )

    assert "Conditionally Ready" in text
    assert "90.00%" in text
    assert "Certification boundaries" in text
