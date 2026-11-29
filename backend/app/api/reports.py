from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.db.database import get_db
from app.models.assessment_report import AssessmentReport

from app.schemas.assessment_report import (
    AssessmentReportSummary,
    AssessmentReportDetail,
    ReportType,
    ExportFormat,
)

from app.services.assessment_snapshot_service import (
    verify_report_integrity,
)

from app.services.assessment_export_service import (
    export_report_json,
    export_report_csv,
)

from app.services.assessment_pdf_service import (
    generate_assessment_pdf,
)


router = APIRouter(
    prefix="/api/reports",
    tags=["Assessment Reports"],
)


def get_report_or_404(
    report_id: int,
    db: Session,
):
    report = db.get(
        AssessmentReport,
        report_id,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Assessment report not found.",
        )

    return report


@router.get(
    "/",
    response_model=list[AssessmentReportSummary],
)
def list_reports(
    project_id: int | None = Query(
        default=None,
        gt=0,
    ),
    report_type: ReportType | None = None,
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
):
    statement = select(
        AssessmentReport
    ).options(
        defer(AssessmentReport.payload)
    )

    if project_id is not None:
        statement = statement.where(
            AssessmentReport.project_id == project_id
        )

    if report_type is not None:
        statement = statement.where(
            AssessmentReport.report_type == report_type
        )

    statement = (
        statement
        .order_by(AssessmentReport.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{report_id}",
    response_model=AssessmentReportDetail,
)
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
):
    report = get_report_or_404(
        report_id,
        db,
    )

    summary = AssessmentReportSummary.model_validate(
        report
    ).model_dump()

    return {
        **summary,
        "payload": report.payload,
        "integrity_verified": (
            verify_report_integrity(report)
        ),
    }


@router.get("/{report_id}/verify")
def verify_report(
    report_id: int,
    db: Session = Depends(get_db),
):
    report = get_report_or_404(
        report_id,
        db,
    )

    return {
        "report_id": report.id,
        "payload_hash": report.payload_hash,
        "integrity_verified": (
            verify_report_integrity(report)
        ),
    }


@router.get("/{report_id}/download")
def download_report(
    report_id: int,
    format: ExportFormat = "pdf",
    db: Session = Depends(get_db),
):
    report = get_report_or_404(
        report_id,
        db,
    )

    if not verify_report_integrity(report):
        raise HTTPException(
            status_code=409,
            detail="Report integrity check failed.",
        )

    if format == "json":
        content = export_report_json(report)
        media_type = "application/json"

    elif format == "csv":
        content = export_report_csv(report)
        media_type = "text/csv"

    else:
        content = generate_assessment_pdf(report)
        media_type = "application/pdf"

    filename = (
        f"rag-quality-{report.report_type}"
        f"-{report.id}.{format}"
    )

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
        },
    )


@router.delete(
    "/{report_id}",
    status_code=204,
)
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
):
    report = get_report_or_404(
        report_id,
        db,
    )

    try:
        db.delete(report)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return Response(status_code=204)
