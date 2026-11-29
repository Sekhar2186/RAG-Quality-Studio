from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


ReportType = Literal[
    "evaluation",
    "comparison",
    "readiness",
]

ExportFormat = Literal[
    "json",
    "csv",
    "pdf",
]


class AssessmentReportSummary(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    project_id: int
    report_type: ReportType
    title: str
    source_run_ids: list[int]
    schema_version: str
    payload_hash: str
    created_at: datetime


class AssessmentReportDetail(
    AssessmentReportSummary
):
    payload: dict[str, Any]
    integrity_verified: bool
