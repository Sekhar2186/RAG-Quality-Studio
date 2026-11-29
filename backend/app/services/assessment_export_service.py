import csv
import json
from io import StringIO

from app.schemas.assessment_report import (
    AssessmentReportSummary,
)

from app.services.assessment_snapshot_service import (
    verify_report_integrity,
)


def build_report_envelope(report):
    if not verify_report_integrity(report):
        raise ValueError(
            "Assessment report integrity check failed."
        )

    metadata = AssessmentReportSummary.model_validate(
        report
    ).model_dump(mode="json")

    return {
        "metadata": metadata,
        "integrity_verified": True,
        "assessment": report.payload,
    }


def export_report_json(report):
    envelope = build_report_envelope(report)

    return json.dumps(
        envelope,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ).encode("utf-8")


def safe_csv_value(value):
    if value is None:
        return "Not evaluated"

    if isinstance(value, (dict, list)):
        value = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
        )

    if isinstance(value, str):
        if (
            value.lstrip().startswith(
                ("=", "+", "-", "@")
            )
            or value.startswith(("\t", "\r", "\n"))
        ):
            return "'" + value

    return value


def flatten_payload(value, path=""):
    if isinstance(value, dict) and value:
        for key, item in value.items():
            escaped_key = (
                str(key)
                .replace("~", "~0")
                .replace("/", "~1")
            )

            yield from flatten_payload(
                item,
                f"{path}/{escaped_key}",
            )

    elif isinstance(value, list) and value:
        for index, item in enumerate(value):
            yield from flatten_payload(
                item,
                f"{path}/{index}",
            )

    else:
        yield path or "/", value


def export_report_csv(report):
    envelope = build_report_envelope(report)

    output = StringIO(newline="")

    writer = csv.writer(output)

    writer.writerow([
        "Report ID",
        "Report Type",
        "Field",
        "Value",
        "Data Type",
    ])

    for path, value in flatten_payload(envelope):
        writer.writerow([
            report.id,
            report.report_type,
            safe_csv_value(path),
            safe_csv_value(value),
            type(value).__name__,
        ])

    return output.getvalue().encode("utf-8-sig")
