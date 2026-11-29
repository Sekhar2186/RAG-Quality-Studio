
from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)


def format_percent(value):
    if value is None:
        return "N/A"
    return f"{value * 100:.1f}%"


def generate_optimization_report(
    comparison,
    dataset_name,
    project_name,
):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="RAG Quality Studio - Optimization Report",
        author="RAG Quality Studio",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontSize=20,
            leading=26,
            textColor=colors.HexColor("#0F172A"),
            alignment=TA_CENTER,
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportHeading",
            parent=styles["Heading2"],
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#1D4ED8"),
            spaceBefore=16,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportBody",
            parent=styles["BodyText"],
            fontSize=9,
            leading=14,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportTable",
            parent=styles["BodyText"],
            fontSize=7,
            leading=10,
        )
    )

    story = []

    story.append(
        Paragraph(
            "RAG Quality Studio",
            styles["ReportTitle"],
        )
    )

    story.append(
        Paragraph(
            "Retrieval Optimization Experiment Report",
            styles["Heading2"],
        )
    )

    story.append(Spacer(1, 8))

    metadata = [
        ["Project", str(project_name)],
        ["Dataset", str(dataset_name)],
        ["Dataset ID", str(comparison["dataset_id"])],
        ["Runs Compared", str(comparison["run_count"])],
        [
            "Generated",
            datetime.now(timezone.utc).strftime(
                "%d %B %Y, %H:%M UTC"
            ),
        ],
    ]

    metadata_table = Table(
        metadata,
        colWidths=[42 * mm, 125 * mm],
        hAlign="LEFT",
    )

    metadata_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1),
                 colors.HexColor("#EFF6FF")),
                ("TEXTCOLOR", (0, 0), (0, -1),
                 colors.HexColor("#1E40AF")),
                ("FONTNAME", (0, 0), (0, -1),
                 "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("LINEBELOW", (0, 0), (-1, -2),
                 0.3, colors.HexColor("#CBD5E1")),
            ]
        )
    )

    story.append(metadata_table)

    story.append(
        Paragraph(
            "1. Experiment Objective",
            styles["ReportHeading"],
        )
    )

    story.append(
        Paragraph(
            "This experiment compares saved "
            "Retrieval-Augmented Generation evaluations "
            "using different Top-K retrieval settings. "
            "The objective is to examine retrieval quality, "
            "answer similarity, and faithfulness, and to "
            "identify a promising configuration for "
            "further testing.",
            styles["ReportBody"],
        )
    )

    story.append(
        Paragraph(
            "2. Evaluation Results",
            styles["ReportHeading"],
        )
    )

    headers = [
        "Run",
        "Top-K",
        "Precision",
        "Recall",
        "Semantic",
        "Faithful",
        "Quality",
    ]

    rows = [headers]

    for run in comparison["runs"]:
        metrics = run["metrics"]

        rows.append(
            [
                f"#{run['run_id']}",
                str(run["k"]),
                format_percent(
                    metrics["precision_at_k"]
                ),
                format_percent(
                    metrics["recall_at_k"]
                ),
                format_percent(
                    metrics["semantic_similarity"]
                ),
                format_percent(
                    metrics["faithfulness_score"]
                ),
                format_percent(
                    run["quality_score"]
                ),
            ]
        )

    results_table = Table(
        rows,
        colWidths=[
            16 * mm,
            17 * mm,
            27 * mm,
            25 * mm,
            29 * mm,
            26 * mm,
            27 * mm,
        ],
        repeatRows=1,
        hAlign="LEFT",
    )

    results_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0),
                 colors.white),
                ("FONTNAME", (0, 0), (-1, 0),
                 "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [
                     colors.white,
                     colors.HexColor("#F1F5F9"),
                 ]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("LINEBELOW", (0, 0), (-1, 0),
                 0.5, colors.HexColor("#64748B")),
            ]
        )
    )

    story.append(results_table)

    story.append(
        Paragraph(
            "3. Recommendation",
            styles["ReportHeading"],
        )
    )

    recommendation = comparison.get("recommendation")

    if recommendation:
        story.append(
            Paragraph(
                f"Provisional best configuration: "
                f"<b>Top-K = {recommendation['k']}</b> "
                f"(Run #{recommendation['run_id']}). "
                f"Weighted quality score: "
                f"<b>{format_percent(recommendation['quality_score'])}</b>.",
                styles["ReportBody"],
            )
        )

        story.append(
            Paragraph(
                recommendation["reason"],
                styles["ReportBody"],
            )
        )
    else:
        story.append(
            Paragraph(
                "No recommendation was generated because "
                "the selected runs do not satisfy the "
                "comparison requirements.",
                styles["ReportBody"],
            )
        )

    story.append(
        Paragraph(
            "4. Scoring Method",
            styles["ReportHeading"],
        )
    )

    weights = comparison["weights"]

    weight_rows = [
        ["Metric", "Weight"],
    ]

    for metric, weight in weights.items():
        weight_rows.append(
            [
                metric.replace("_", " ").title(),
                format_percent(weight),
            ]
        )

    weight_table = Table(
        weight_rows,
        colWidths=[100 * mm, 45 * mm],
        hAlign="LEFT",
    )

    weight_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#DBEAFE")),
                ("FONTNAME", (0, 0), (-1, 0),
                 "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [
                     colors.white,
                     colors.HexColor("#F8FAFC"),
                 ]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story.append(weight_table)

    story.append(
        Paragraph(
            "The weighted score is a project-defined "
            "heuristic. It is not a universally validated "
            "measure of RAG quality. Missing metrics are "
            "excluded from the score and metric coverage "
            "is reported separately.",
            styles["ReportBody"],
        )
    )

    story.append(
        Paragraph(
            "5. Comparison Limitations",
            styles["ReportHeading"],
        )
    )

    warnings = comparison.get("warnings", [])

    if warnings:
        for warning in warnings:
            story.append(
                Paragraph(
                    f"- {warning}",
                    styles["ReportBody"],
                )
            )
    else:
        story.append(
            Paragraph(
                "No additional warnings were reported.",
                styles["ReportBody"],
            )
        )

    story.append(
        Paragraph(
            "6. Suggested Improvements",
            styles["ReportHeading"],
        )
    )

    suggestions = [
        "Repeat each Top-K configuration several times "
        "to assess generation variability.",
        "Expand the evaluation dataset to cover more "
        "questions and difficult retrieval cases.",
        "Keep document versions, relevance labels, "
        "and generation settings fixed across experiments.",
        "Measure answer latency and resource usage "
        "alongside quality.",
        "Review faithfulness judgments manually "
        "because automated judges can make errors.",
    ]

    for suggestion in suggestions:
        story.append(
            Paragraph(
                f"- {suggestion}",
                styles["ReportBody"],
            )
        )

    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "Evaluate. Diagnose. Compare. Improve.",
            styles["ReportBody"],
        )
    )

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(
            colors.HexColor("#64748B")
        )
        canvas.drawRightString(
            A4[0] - 18 * mm,
            12 * mm,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    document.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number,
    )

    buffer.seek(0)
    return buffer.getvalue()
