import hashlib
import hmac
import json

from sqlalchemy.orm import Session

from app.models.assessment_report import AssessmentReport


SUPPORTED_REPORT_TYPES = {
    "evaluation",
    "comparison",
    "readiness",
}

SCHEMA_VERSION = "1.0"


def canonical_json(payload: dict) -> str:
    if not isinstance(payload, dict):
        raise ValueError(
            "Assessment payload must be an object."
        )

    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def calculate_payload_hash(payload: dict) -> str:
    encoded = canonical_json(payload).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def verify_report_integrity(
    report: AssessmentReport,
) -> bool:
    try:
        actual_hash = calculate_payload_hash(
            report.payload
        )

        return hmac.compare_digest(
            actual_hash,
            report.payload_hash,
        )

    except (TypeError, ValueError):
        return False


def positive_integer(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value > 0
    )


def validate_snapshot(
    report_type: str,
    payload: dict,
):
    if report_type not in SUPPORTED_REPORT_TYPES:
        raise ValueError(
            "Unsupported assessment report type."
        )

    if not isinstance(payload, dict):
        raise ValueError(
            "Assessment payload must be an object."
        )

    project_id = payload.get("project_id")

    if not positive_integer(project_id):
        raise ValueError(
            "Invalid assessment project ID."
        )

    if report_type == "evaluation":
        required = {
            "run_id",
            "summary",
            "results",
            "trace_count",
            "faithfulness_summary",
        }

        source_run_ids = [
            payload.get("run_id")
        ]

    elif report_type == "comparison":
        required = {
            "baseline_run_id",
            "optimized_run_id",
            "matching",
            "metric_comparison",
            "failure_resolution",
            "recommendation_validation",
            "optimization_verdict",
        }

        source_run_ids = [
            payload.get("baseline_run_id"),
            payload.get("optimized_run_id"),
        ]

    else:
        required = {
            "run_id",
            "policy",
            "quality_gates",
            "evidence_sufficiency",
            "risk_assessment",
            "verdict",
        }

        source_run_ids = [
            payload.get("run_id")
        ]

    missing = required.difference(payload)

    if missing:
        raise ValueError(
            "Missing assessment fields: "
            + ", ".join(sorted(missing))
        )

    if not all(
        positive_integer(run_id)
        for run_id in source_run_ids
    ):
        raise ValueError(
            "Invalid assessment source run ID."
        )

    if len(set(source_run_ids)) != len(source_run_ids):
        raise ValueError(
            "Assessment source runs must be distinct."
        )

    canonical_json(payload)

    return project_id, source_run_ids


def build_report_title(
    report_type: str,
    payload: dict,
) -> str:
    if report_type == "comparison":
        return (
            "Optimization comparison — "
            f"Run #{payload['baseline_run_id']} "
            f"to Run #{payload['optimized_run_id']}"
        )

    source_name = str(
        payload.get("source_name")
        or "External RAG"
    )

    run_id = payload["run_id"]

    prefix = (
        "External evaluation"
        if report_type == "evaluation"
        else "Deployment readiness"
    )

    return (
        f"{prefix} — "
        f"{source_name} — Run #{run_id}"
    )[:300]


def save_assessment_snapshot(
    db: Session,
    report_type: str,
    payload: dict,
) -> AssessmentReport:

    project_id, source_run_ids = validate_snapshot(
        report_type,
        payload,
    )

    snapshot = json.loads(
        canonical_json(payload)
    )

    report = AssessmentReport(
        project_id=project_id,
        report_type=report_type,
        title=build_report_title(
            report_type,
            snapshot,
        ),
        source_run_ids=source_run_ids,
        schema_version=SCHEMA_VERSION,
        payload=snapshot,
        payload_hash=calculate_payload_hash(
            snapshot
        ),
    )

    try:
        db.add(report)
        db.commit()
        db.refresh(report)

    except Exception:
        db.rollback()
        raise

    return report
