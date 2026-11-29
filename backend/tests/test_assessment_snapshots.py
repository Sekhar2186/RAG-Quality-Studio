import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.assessment_report import AssessmentReport

from app.services.assessment_snapshot_service import (
    calculate_payload_hash,
    verify_report_integrity,
    validate_snapshot,
    save_assessment_snapshot,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")

    AssessmentReport.__table__.create(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


@pytest.fixture
def evaluation():
    return {
        "project_id": 3,
        "run_id": 4,
        "source_name": "College Chatbot",
        "trace_count": 1,
        "summary": {
            "recall_at_k": {
                "mean": 0.5,
                "evaluated_count": 1,
                "total_count": 1,
            }
        },
        "faithfulness_summary": {},
        "results": [
            {
                "trace_id": 1,
                "metrics": {
                    "recall_at_k": 0.5,
                    "faithfulness_score": None,
                },
            }
        ],
    }


@pytest.fixture
def comparison():
    return {
        "project_id": 3,
        "baseline_run_id": 4,
        "optimized_run_id": 5,
        "matching": {},
        "metric_comparison": {},
        "failure_resolution": {},
        "recommendation_validation": {},
        "optimization_verdict": {
            "verdict": "improved"
        },
    }


@pytest.fixture
def readiness():
    return {
        "project_id": 3,
        "run_id": 5,
        "source_name": "College Chatbot",
        "policy": {},
        "quality_gates": {},
        "evidence_sufficiency": {},
        "risk_assessment": {},
        "verdict": {
            "readiness_verdict": "conditionally_ready"
        },
    }


def test_hash_is_deterministic():
    payload = {"a": 1, "b": 2}

    assert (
        calculate_payload_hash(payload)
        == calculate_payload_hash(payload)
    )


def test_hash_ignores_dictionary_order():
    assert (
        calculate_payload_hash({"a": 1, "b": 2})
        == calculate_payload_hash({"b": 2, "a": 1})
    )


def test_hash_detects_changed_value():
    assert (
        calculate_payload_hash({"score": 0.5})
        != calculate_payload_hash({"score": 1.0})
    )


def test_hash_preserves_missing_value():
    assert (
        calculate_payload_hash({"score": None})
        != calculate_payload_hash({"score": 0})
    )


def test_hash_preserves_list_order():
    assert (
        calculate_payload_hash({"ids": [1, 2]})
        != calculate_payload_hash({"ids": [2, 1]})
    )


def test_hash_supports_unicode():
    result = calculate_payload_hash(
        {"question": "తెలుగు"}
    )

    assert len(result) == 64


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_values_rejected(value):
    with pytest.raises(ValueError):
        calculate_payload_hash(
            {"score": value}
        )


@pytest.mark.parametrize(
    "value",
    [None, [], "text", 42],
)
def test_invalid_payload_rejected(value):
    with pytest.raises(ValueError):
        calculate_payload_hash(value)


def test_evaluation_snapshot(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    assert report.id > 0
    assert report.project_id == 3
    assert report.report_type == "evaluation"
    assert report.source_run_ids == [4]
    assert report.payload == evaluation
    assert verify_report_integrity(report)


def test_comparison_snapshot(db, comparison):
    report = save_assessment_snapshot(
        db,
        "comparison",
        comparison,
    )

    assert report.source_run_ids == [4, 5]
    assert report.report_type == "comparison"
    assert verify_report_integrity(report)


def test_readiness_snapshot(db, readiness):
    report = save_assessment_snapshot(
        db,
        "readiness",
        readiness,
    )

    assert report.source_run_ids == [5]
    assert report.report_type == "readiness"
    assert verify_report_integrity(report)


def test_snapshot_is_independent(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    evaluation["summary"]["recall_at_k"]["mean"] = 1

    assert (
        report.payload["summary"]["recall_at_k"]["mean"]
        == 0.5
    )


def test_missing_metrics_preserved(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    assert (
        report.payload["results"][0]["metrics"][
            "faithfulness_score"
        ]
        is None
    )


def test_integrity_detects_modified_payload(
    db,
    evaluation,
):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    report.payload = {
        **report.payload,
        "trace_count": 999,
    }

    assert not verify_report_integrity(report)


def test_report_persists_after_commit(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    report_id = report.id

    db.expunge_all()

    loaded = db.get(
        AssessmentReport,
        report_id,
    )

    assert loaded is not None
    assert loaded.payload == evaluation
    assert verify_report_integrity(loaded)


def test_separate_assessment_records(db, evaluation):
    first = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    second = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    assert first.id != second.id

    assert (
        first.payload_hash
        == second.payload_hash
    )


def test_unknown_report_type(evaluation):
    with pytest.raises(ValueError):
        validate_snapshot(
            "unknown",
            evaluation,
        )


@pytest.mark.parametrize(
    "project_id",
    [None, 0, -1, True, "3", 3.5],
)
def test_invalid_project_id(
    evaluation,
    project_id,
):
    evaluation["project_id"] = project_id

    with pytest.raises(ValueError):
        validate_snapshot(
            "evaluation",
            evaluation,
        )


@pytest.mark.parametrize(
    "run_id",
    [None, 0, -1, True, "4", 4.5],
)
def test_invalid_run_id(evaluation, run_id):
    evaluation["run_id"] = run_id

    with pytest.raises(ValueError):
        validate_snapshot(
            "evaluation",
            evaluation,
        )


def test_same_comparison_runs(comparison):
    comparison["optimized_run_id"] = 4

    with pytest.raises(ValueError):
        validate_snapshot(
            "comparison",
            comparison,
        )


@pytest.mark.parametrize(
    "field",
    [
        "summary",
        "results",
        "trace_count",
        "faithfulness_summary",
    ],
)
def test_missing_evaluation_field(
    evaluation,
    field,
):
    del evaluation[field]

    with pytest.raises(ValueError):
        validate_snapshot(
            "evaluation",
            evaluation,
        )


def test_missing_comparison_verdict(comparison):
    del comparison["optimization_verdict"]

    with pytest.raises(ValueError):
        validate_snapshot(
            "comparison",
            comparison,
        )


def test_missing_readiness_policy(readiness):
    del readiness["policy"]

    with pytest.raises(ValueError):
        validate_snapshot(
            "readiness",
            readiness,
        )


def test_schema_version(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    assert report.schema_version == "1.0"


def test_report_title(db, evaluation):
    report = save_assessment_snapshot(
        db,
        "evaluation",
        evaluation,
    )

    assert "College Chatbot" in report.title
    assert "Run #4" in report.title


def test_failed_validation_creates_no_record(
    db,
    evaluation,
):
    evaluation["run_id"] = None

    with pytest.raises(ValueError):
        save_assessment_snapshot(
            db,
            "evaluation",
            evaluation,
        )

    assert db.query(AssessmentReport).count() == 0
