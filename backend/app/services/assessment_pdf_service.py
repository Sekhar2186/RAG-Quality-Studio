import json
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.services.assessment_export_service import (
    build_report_envelope,
)

from reportlab.graphics.shapes import (
    Drawing,
    Rect,
    String,
)

from collections import Counter
import math


NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#1D4ED8")
SLATE = colors.HexColor("#64748B")
LIGHT = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")


def add_items(story, styles, items):
    if items is None:
        add_body(
            story,
            styles,
            "Information not available.",
        )
        return

    if not items:
        add_body(
            story,
            styles,
            "No entries reported.",
        )
        return

    if not isinstance(items, list):
        items = [items]

    for item in items:
        if isinstance(item, (dict, list)):
            add_structured_evidence(
                story,
                styles,
                item,
            )
        else:
            text = display(item)

            if "_" in text and " " not in text:
                text = label(text)

            add_body(
                story,
                styles,
                "- " + text,
            )

def display(value):
    if value is None:
        return "Not evaluated"

    if isinstance(value, bool):
        return "Yes" if value else "No"

    if isinstance(value, float):
        return f"{value:.4f}"

    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            ensure_ascii=False,
        )

    return str(value)


def metric_display(metric, value):
    if value is None:
        return "Not evaluated"

    if not isinstance(value, (int, float)):
        return display(value)

    if metric == "generation_time_seconds":
        return f"{value:.3f} s"

    return f"{value * 100:.2f}%"


def make_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="StudioTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=29,
            textColor=NAVY,
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="StudioHeading",
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=18,
            textColor=BLUE,
            spaceBefore=15,
            spaceAfter=8,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="StudioBody",
            fontName="Helvetica",
            fontSize=9,
            leading=14,
            textColor=NAVY,
            spaceAfter=7,
            splitLongWords=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="StudioCell",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=NAVY,
            splitLongWords=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="StudioTableHeader",
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=colors.white,
        )
    )

    return styles


def paragraph(value, style):
    text = display(value)

    text = "".join(
        character
        for character in text
        if ord(character) >= 32
        or character in "\n\t\r"
    )

    return Paragraph(
        escape(text).replace("\n", "<br/>"),
        style,
    )


def add_heading(story, styles, text):
    story.append(
        paragraph(text, styles["StudioHeading"])
    )


def add_body(story, styles, text):
    story.append(
        paragraph(text, styles["StudioBody"])
    )


def add_table(story, styles, headers, rows, widths):
    data = [
        [
            paragraph(
                header,
                styles["StudioTableHeader"],
            )
            for header in headers
        ]
    ]

    for row in rows:
        data.append([
            paragraph(
                value,
                styles["StudioCell"],
            )
            for value in row
        ])

    if not rows:
        data.append([
            paragraph(
                "No entries available",
                styles["StudioCell"],
            )
        ] + [""] * (len(headers) - 1))

    table = Table(
        data,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
        splitByRow=1,
        splitInRow=1,
    )

    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, LIGHT]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 0), (-1, -1),
             0.25, BORDER),
        ])
    )

    story.append(table)
    story.append(Spacer(1, 8))


def add_items(story, styles, items):
    if not items:
        add_body(
            story,
            styles,
            "No entries reported.",
        )
        return

    for item in items:
        add_body(
            story,
            styles,
            "- " + display(item),
        )


def add_evaluation_sections(story, styles, payload):
    add_heading(
        story, styles, "1. Evaluation configuration"
    )

    add_table(
        story,
        styles,
        ["Setting", "Value"],
        [
            ["Trace count", payload.get("trace_count")],
            ["Top-K", payload.get("k")],
            ["Semantic evaluation",
             payload.get("include_semantic")],
            ["Faithfulness evaluation",
             payload.get("include_faithfulness")],
            ["Failure diagnosis",
             payload.get("include_diagnosis")],
            ["Improvement advisor",
             payload.get("include_advice")],
        ],
        [65 * mm, 103 * mm],
    )

    add_heading(
        story, styles, "2. Evaluation metrics"
    )

    rows = []

    for metric, result in payload.get(
        "summary", {}
    ).items():

        rows.append([
            label(metric),
            metric_display(
                metric, result.get("mean")
            ),
            result.get("evaluated_count"),
            result.get("total_count"),
        ])

    add_table(
        story,
        styles,
        ["Metric", "Mean", "Evaluated", "Total"],
        rows,
        [68 * mm, 44 * mm, 28 * mm, 28 * mm],
    )

    add_heading(
        story, styles, "3. Faithfulness reliability"
    )

    reliability = payload.get(
        "faithfulness_summary", {}
    )

    add_table(
        story,
        styles,
        ["Indicator", "Value"],
        [
            [
                "Raw faithfulness",
                metric_display(
                    "faithfulness_score",
                    reliability.get("raw_mean"),
                ),
            ],
            [
                "Diagnostic faithfulness",
                metric_display(
                    "faithfulness_score",
                    reliability.get("diagnostic_mean"),
                ),
            ],
            [
                "Diagnostic coverage",
                metric_display(
                    "coverage",
                    reliability.get("diagnostic_coverage"),
                ),
            ],
            [
                "Excluded scores",
                reliability.get("excluded_score_count"),
            ],
            [
                "Evaluator review required",
                reliability.get("requires_review_count"),
            ],
        ],
        [85 * mm, 83 * mm],
    )

    add_heading(
        story, styles, "4. Failure findings"
    )

    rows = []

    for result in payload.get("results", []):
        diagnosis = result.get("diagnosis") or {}

        for finding in diagnosis.get("findings", []):
            rows.append([
                result.get("trace_id"),
                result.get("question"),
                label(finding.get("code")),
                label(finding.get("severity")),
            ])

    add_table(
        story,
        styles,
        ["Trace", "Question", "Finding", "Severity"],
        rows,
        [16 * mm, 70 * mm, 55 * mm, 27 * mm],
    )

    add_heading(
        story, styles, "5. Improvement recommendations"
    )

    plan = payload.get("run_improvement_plan")

    if not plan:
        add_body(
            story,
            styles,
            "Run-level recommendations were not supplied.",
        )
    else:
        for section in (
            "rag_improvements",
            "evaluator_improvements",
            "evaluation_improvements",
        ):
            add_body(story, styles, label(section))

            for group in plan.get(section, []):
                add_body(
                    story,
                    styles,
                    label(group.get("group_code")),
                )

                add_body(
                    story,
                    styles,
                    "Priority: "
                    + display(group.get("priority")),
                )

                add_body(
                    story,
                    styles,
                    "Affected traces: "
                    + display(
                        group.get("affected_trace_count")
                    ),
                )

                add_items(
                    story,
                    styles,
                    group.get("actions", []),
                )

    add_heading(
        story, styles, "6. Trace-level evidence"
    )

    for result in payload.get("results", []):
        add_body(
            story,
            styles,
            f"Trace #{result.get('trace_id')}: "
            f"{result.get('question', '')}",
        )

        add_table(
            story,
            styles,
            ["Metric", "Value"],
            [
                [
                    label(metric),
                    metric_display(metric, value),
                ]
                for metric, value in result.get(
                    "metrics", {}
                ).items()
            ],
            [95 * mm, 73 * mm],
        )

        details = result.get(
            "faithfulness_details"
        ) or {}

        for claim in details.get("claims", []):
            add_body(
                story,
                styles,
                "Claim: " + display(claim.get("claim")),
            )

            add_body(
                story,
                styles,
                "Verdict: "
                + label(claim.get("verdict")),
            )

            add_body(
                story,
                styles,
                "Reason: "
                + display(claim.get("reason")),
            )

        add_items(
            story,
            styles,
            result.get("evaluation_errors", []),
        )


def add_comparison_sections(story, styles, payload):
    verdict = payload.get(
        "optimization_verdict", {}
    )

    add_heading(
        story, styles, "1. Optimization verdict"
    )

    add_body(
        story,
        styles,
        label(verdict.get("verdict")),
    )

    add_body(
        story,
        styles,
        verdict.get("explanation"),
    )

    add_heading(
        story, styles, "2. Benchmark matching"
    )

    matching = payload.get("matching", {})

    add_table(
        story,
        styles,
        ["Indicator", "Value"],
        [
            ["Baseline traces",
             matching.get("baseline_trace_count")],
            ["Optimized traces",
             matching.get("optimized_trace_count")],
            ["Matched traces",
             matching.get("matched_count")],
            ["Added traces",
             matching.get("added_count")],
            ["Removed traces",
             matching.get("removed_count")],
            ["Complete matching",
             matching.get("complete_matching")],
        ],
        [85 * mm, 83 * mm],
    )

    add_heading(
        story, styles, "3. Paired metric comparison"
    )

    summary = payload.get(
        "metric_comparison", {}
    ).get("summary", {})

    rows = []

    for metric, item in summary.get(
        "metrics", {}
    ).items():

        rows.append([
            label(metric),
            metric_display(
                metric, item.get("baseline_mean")
            ),
            metric_display(
                metric, item.get("optimized_mean")
            ),
            label(item.get("direction")),
        ])

    add_table(
        story,
        styles,
        ["Metric", "Baseline", "Optimized", "Direction"],
        rows,
        [58 * mm, 38 * mm, 38 * mm, 34 * mm],
    )

    add_heading(
        story, styles, "4. Failure resolution"
    )

    resolution = payload.get(
        "failure_resolution", {}
    ).get("summary", {})

    add_structured_evidence(
    story,
    styles,
    resolution,
)
    add_heading(
        story, styles, "5. Recommendation validation"
    )

    validation = payload.get(
        "recommendation_validation", {}
    )

    add_structured_evidence(
    story,
    styles,
    validation.get("summary"),
)

    add_heading(
        story, styles, "6. Blocking reasons and warnings"
    )

    add_items(
        story,
        styles,
        verdict.get("blocking_reasons", []),
    )

    add_items(
        story,
        styles,
        verdict.get("warnings", []),
    )

    add_heading(
        story, styles, "7. Recommended next actions"
    )

    add_items(
        story,
        styles,
        verdict.get("next_actions", []),
    )

    add_heading(
        story, styles, "8. Comparison limitations"
    )

    add_items(
        story,
        styles,
        verdict.get("limitations", []),
    )


def add_readiness_sections(story, styles, payload):
    verdict = payload.get("verdict", {})
    policy = payload.get("policy", {})

    add_heading(
        story, styles, "1. Deployment readiness verdict"
    )

    add_body(
        story,
        styles,
        label(verdict.get("readiness_verdict")),
    )

    add_body(
        story,
        styles,
        verdict.get("explanation"),
    )

    add_heading(
        story, styles, "2. Assessment policy"
    )

    add_table(
        story,
        styles,
        ["Policy setting", "Value"],
        [
            [label(key), value]
            for key, value in policy.items()
            if key != "metric_requirements"
        ],
        [90 * mm, 78 * mm],
    )

    add_heading(
        story, styles, "3. Quality gates"
    )

    gates = payload.get(
        "quality_gates", {}
    ).get("gates", [])

    rows = []

    for gate in gates:
        metric = gate.get("metric", "")

        rows.append([
            label(metric),
            metric_display(
                metric, gate.get("threshold")
            ),
            metric_display(
                metric, gate.get("actual_mean")
            ),
            metric_display(
                "coverage", gate.get("coverage")
            ),
            label(gate.get("status")),
        ])

    add_table(
        story,
        styles,
        [
            "Metric",
            "Threshold",
            "Observed",
            "Coverage",
            "Status",
        ],
        rows,
        [44 * mm, 29 * mm, 29 * mm, 29 * mm, 37 * mm],
    )

    add_heading(
        story, styles, "4. Evidence sufficiency"
    )

    evidence = payload.get(
        "evidence_sufficiency", {}
    )

    add_table(
        story,
        styles,
        ["Indicator", "Value"],
        [
            ["Evidence sufficient",
             evidence.get("evidence_sufficient")],
            ["Trace count",
             evidence.get("trace_count")],
            ["Minimum trace count",
             evidence.get("minimum_trace_count")],
            ["Additional traces required",
             evidence.get("additional_traces_required")],
            ["Unique questions",
             evidence.get("unique_question_count")],
            ["Additional unique questions required",
             evidence.get(
                 "additional_unique_questions_required"
             )],
            ["Diagnosis coverage",
             metric_display(
                 "coverage",
                 evidence.get("diagnosis_coverage"),
             )],
        ],
        [100 * mm, 68 * mm],
    )

    add_heading(
        story, styles, "5. Risk assessment"
    )

    risks = payload.get("risk_assessment", {})

    add_table(
        story,
        styles,
        ["Risk indicator", "Value"],
        [
            ["Critical failure traces",
             risks.get("critical_failure_trace_count")],
            ["Critical failure rate",
             metric_display(
                 "rate",
                 risks.get("critical_failure_rate"),
             )],
            ["Critical failure coverage",
             metric_display(
                 "coverage",
                 risks.get("critical_failure_coverage"),
             )],
            ["Unassessed traces",
             risks.get("unassessed_trace_count")],
            ["Evaluator review traces",
             risks.get("evaluator_review_trace_count")],
            ["Execution error traces",
             risks.get("execution_error_trace_count")],
        ],
        [100 * mm, 68 * mm],
    )

    add_heading(
        story, styles, "6. Blocking reasons"
    )

    add_items(
        story,
        styles,
        verdict.get("blocking_reasons", []),
    )

    add_items(
        story,
        styles,
        verdict.get("evidence_blocking_reasons", []),
    )

    add_heading(
        story, styles, "7. Remaining conditions"
    )

    add_items(
        story,
        styles,
        verdict.get("remaining_conditions", []),
    )

    add_heading(
        story, styles, "8. Recommended actions"
    )

    add_items(
        story,
        styles,
        verdict.get("recommended_actions", []),
    )

    add_heading(
        story, styles, "9. Certification boundaries"
    )

    add_table(
        story,
        styles,
        ["Indicator", "Verified"],
        [
            ["Independent human review",
             verdict.get("human_review_verified")],
            ["Deployment authorized",
             verdict.get("deployment_authorized")],
            ["Production safety certified",
             verdict.get("production_safety_certified")],
        ],
        [110 * mm, 58 * mm],
    )

    add_items(
        story,
        styles,
        verdict.get("limitations", []),
    )

GREEN = colors.HexColor("#15803D")
AMBER = colors.HexColor("#B45309")
RED = colors.HexColor("#B91C1C")
MUTED = colors.HexColor("#94A3B8")


def valid_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def quality_value(value):
    if valid_number(value) and 0 <= value <= 1:
        return value

    return None


def metric_name(metric):
    names = {
        "precision_at_k": "Precision@K",
        "recall_at_k": "Recall@K",
        "reciprocal_rank": "MRR",
        "exact_match": "Exact match",
        "citation_validity": "Citation validity",
        "semantic_similarity": "Semantic similarity",
        "faithfulness_score": "Faithfulness",
        "generation_time_seconds": "Generation latency",
    }

    return names.get(metric, label(metric))


def verdict_color(verdict):
    if verdict in {
        "improved",
        "ready_under_assessed_policy",
        "passed",
    }:
        return GREEN

    if verdict in {
        "not_ready",
        "regressed",
        "failed",
    }:
        return RED

    return AMBER


def add_verdict_banner(
    story,
    styles,
    verdict,
    explanation,
):
    banner = Table(
        [[
            paragraph(
                label(verdict),
                ParagraphStyle(
                    "VerdictBanner",
                    fontName="Helvetica-Bold",
                    fontSize=18,
                    leading=24,
                    textColor=colors.white,
                ),
            )
        ]],
        colWidths=[168 * mm],
    )

    banner.setStyle(TableStyle([
        (
            "BACKGROUND",
            (0, 0),
            (-1, -1),
            verdict_color(verdict),
        ),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
    ]))

    story.append(banner)
    story.append(Spacer(1, 8))

    add_body(story, styles, explanation)


def add_kpi_cards(story, styles, cards):
    if not cards:
        return

    rows = [
        [
            paragraph(
                title,
                styles["StudioCell"],
            )
            for title, value in cards
        ],
        [
            paragraph(
                value,
                ParagraphStyle(
                    "KPIValue",
                    fontName="Helvetica-Bold",
                    fontSize=17,
                    leading=22,
                    textColor=NAVY,
                    splitLongWords=True,
                ),
            )
            for title, value in cards
        ],
    ]

    table = Table(
        rows,
        colWidths=[
            168 * mm / len(cards)
        ] * len(cards),
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))

    story.append(table)
    story.append(Spacer(1, 12))


def add_quality_chart(
    story,
    styles,
    entries,
    paired=False,
    secondary_label="Optimized",
):
    if not entries:
        add_body(
            story,
            styles,
            "No chartable metrics available.",
        )
        return

    width = 168 * mm
    row_height = 36 if paired else 25
    height = len(entries) * row_height + 32

    drawing = Drawing(width, height)

    start_x = 135
    bar_width = width - start_x - 65

    def draw_bar(value, y, color):
        drawing.add(Rect(
            start_x,
            y,
            bar_width,
            9,
            fillColor=LIGHT,
            strokeColor=None,
        ))

        normalized = quality_value(value)

        if normalized is not None:
            if normalized > 0:
                drawing.add(Rect(
                    start_x,
                    y,
                    bar_width * normalized,
                    9,
                    fillColor=color,
                    strokeColor=None,
                ))

            text = f"{normalized * 100:.1f}%"

        else:
            text = "N/E"

        drawing.add(String(
            start_x + bar_width + 7,
            y,
            text,
            fontName="Helvetica",
            fontSize=8,
            fillColor=NAVY,
        ))

    for index, entry in enumerate(entries):
        name = entry[0]
        y = height - 25 - index * row_height

        drawing.add(String(
            0,
            y,
            str(name),
            fontName="Helvetica",
            fontSize=8,
            fillColor=NAVY,
        ))

        if paired:
            draw_bar(entry[1], y, MUTED)
            draw_bar(entry[2], y - 13, BLUE)
        else:
            draw_bar(entry[1], y, BLUE)

    if paired:
        drawing.add(Rect(
            0, 2, 9, 9,
            fillColor=MUTED,
            strokeColor=None,
        ))

        drawing.add(String(
            14, 3,
            "Baseline" if secondary_label == "Optimized"
            else "Required",
            fontSize=8,
            fillColor=SLATE,
        ))

        drawing.add(Rect(
            90, 2, 9, 9,
            fillColor=BLUE,
            strokeColor=None,
        ))

        drawing.add(String(
            104, 3,
            secondary_label,
            fontSize=8,
            fillColor=SLATE,
        ))

    story.append(drawing)

    add_body(
        story,
        styles,
        "N/E = Not evaluated. Missing values are not zero scores.",
    )


def add_evaluation_executive_summary(
    story,
    styles,
    payload,
):
    results = payload.get("results", [])
    summary = payload.get("summary", {})
    reliability = payload.get(
        "faithfulness_summary", {}
    )

    findings = [
        finding
        for result in results
        for finding in (
            result.get("diagnosis") or {}
        ).get("findings", [])
    ]

    diagnosed_count = sum(
        isinstance(result.get("diagnosis"), dict)
        for result in results
    )

    add_kpi_cards(
        story,
        styles,
        [
            (
                "Evaluated traces",
                display(payload.get("trace_count")),
            ),
            (
                "Recall",
                metric_display(
                    "recall_at_k",
                    summary.get(
                        "recall_at_k", {}
                    ).get("mean"),
                ),
            ),
            (
                "Diagnostic faithfulness",
                metric_display(
                    "faithfulness_score",
                    reliability.get("diagnostic_mean"),
                ),
            ),
        ],
    )

    add_heading(
        story,
        styles,
        "Quality performance",
    )

    entries = []

    for metric, item in summary.items():
        if metric == "generation_time_seconds":
            continue

        value = item.get("mean")

        if metric == "faithfulness_score":
            value = reliability.get("diagnostic_mean")

        entries.append((
            metric_name(metric),
            value,
        ))

    add_quality_chart(
        story,
        styles,
        entries,
    )

    add_heading(
        story,
        styles,
        "Failure distribution",
    )

    if diagnosed_count == 0:
        add_body(
            story,
            styles,
            "Failure diagnosis was not available.",
        )

    else:
        add_body(
            story,
            styles,
            f"Diagnosis available for "
            f"{diagnosed_count} of {len(results)} traces. "
            f"{len(findings)} findings were recorded.",
        )

        counts = Counter(
            finding.get("severity", "unknown")
            for finding in findings
        )

        add_table(
            story,
            styles,
            ["Severity", "Findings"],
            [
                [label(severity), count]
                for severity, count in counts.items()
            ],
            [110 * mm, 58 * mm],
        )

    add_body(
        story,
        styles,
        "Faithfulness judgments are provisional. "
        "Findings may overlap within the same trace.",
    )


def add_comparison_executive_summary(
    story,
    styles,
    payload,
):
    verdict = payload.get(
        "optimization_verdict", {}
    )

    matching = payload.get("matching", {})

    summary = payload.get(
        "metric_comparison", {}
    ).get("summary", {})

    metrics = summary.get("metrics", {})

    add_verdict_banner(
        story,
        styles,
        verdict.get("verdict"),
        verdict.get("explanation"),
    )

    add_kpi_cards(
        story,
        styles,
        [
            (
                "Matched traces",
                display(matching.get("matched_count")),
            ),
            (
                "Comparable metrics",
                display(
                    summary.get(
                        "comparable_metric_count"
                    )
                ),
            ),
            (
                "Evidence sufficient",
                display(
                    verdict.get("evidence_sufficient")
                ),
            ),
        ],
    )

    add_heading(
        story,
        styles,
        "Before and after performance",
    )

    entries = [
        (
            metric_name(metric),
            item.get("baseline_mean"),
            item.get("optimized_mean"),
        )
        for metric, item in metrics.items()
        if metric != "generation_time_seconds"
    ]

    add_quality_chart(
        story,
        styles,
        entries,
        paired=True,
    )

    add_body(
        story,
        styles,
        "Only paired, eligible metric evidence is used. "
        "Observed improvement does not establish "
        "statistical significance or optimization causation.",
    )


def add_readiness_executive_summary(
    story,
    styles,
    payload,
):
    verdict = payload.get("verdict", {})

    gates = payload.get(
        "quality_gates", {}
    ).get("gates", [])

    risks = payload.get("risk_assessment", {})

    add_verdict_banner(
        story,
        styles,
        verdict.get("readiness_verdict"),
        verdict.get("explanation"),
    )

    passed = sum(
        gate.get("status") == "passed"
        for gate in gates
    )

    add_kpi_cards(
        story,
        styles,
        [
            (
                "Quality gates passed",
                f"{passed}/{len(gates)}"
                if gates else "N/E",
            ),
            (
                "Critical failure traces",
                display(
                    risks.get(
                        "critical_failure_trace_count"
                    )
                ),
            ),
            (
                "Human review verified",
                display(
                    verdict.get("human_review_verified")
                ),
            ),
        ],
    )

    add_heading(
        story,
        styles,
        "Required versus observed quality",
    )

    entries = [
        (
            metric_name(gate.get("metric", "")),
            gate.get("threshold"),
            gate.get("actual_mean"),
        )
        for gate in gates
        if gate.get("metric") != "generation_time_seconds"
    ]

    add_quality_chart(
        story,
        styles,
        entries,
        paired=True,
        secondary_label="Observed",
    )

    add_body(
        story,
        styles,
        "Quality gate decisions also depend on evidence "
        "coverage and policy requirements. "
        "This assessment does not authorize deployment.",
    )


def add_executive_summary(
    story,
    styles,
    report_type,
    payload,
):
    add_heading(
        story,
        styles,
        "Executive summary",
    )

    if report_type == "evaluation":
        add_evaluation_executive_summary(
            story, styles, payload
        )

    elif report_type == "comparison":
        add_comparison_executive_summary(
            story, styles, payload
        )

    elif report_type == "readiness":
        add_readiness_executive_summary(
            story, styles, payload
        )

    add_heading(
        story,
        styles,
        "Technical assessment",
    )


def add_structured_evidence(
    story,
    styles,
    evidence,
    prefix="",
):
    if evidence is None:
        add_body(
            story,
            styles,
            "Evidence not available.",
        )
        return

    if isinstance(evidence, dict):
        rows = []

        for key, value in evidence.items():
            name = label(key)

            if isinstance(value, (dict, list)):
                continue

            rows.append([name, display(value)])

        if rows:
            add_table(
                story,
                styles,
                ["Indicator", "Value"],
                rows,
                [110 * mm, 58 * mm],
            )

        for key, value in evidence.items():
            if isinstance(value, (dict, list)):
                add_body(
                    story,
                    styles,
                    label(key),
                )

                add_structured_evidence(
                    story,
                    styles,
                    value,
                    prefix=key,
                )

        if not evidence:
            add_body(
                story,
                styles,
                "No entries recorded.",
            )

    elif isinstance(evidence, list):
        if not evidence:
            add_body(
                story,
                styles,
                "No entries recorded.",
            )

        for item in evidence:
            if isinstance(item, (dict, list)):
                add_structured_evidence(
                    story,
                    styles,
                    item,
                    prefix=prefix,
                )
            else:
                add_body(
                    story,
                    styles,
                    "- " + display(item),
                )

    else:
        add_body(
            story,
            styles,
            display(evidence),
        )

def generate_assessment_pdf(report):
    envelope = build_report_envelope(report)

    metadata = envelope["metadata"]
    payload = envelope["assessment"]

    buffer = BytesIO()
    styles = make_styles()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        title=metadata["title"],
        author="RAG Quality Studio",
    )

    story = []

    story.append(
        paragraph(
            "RAG Quality Studio",
            styles["StudioTitle"],
        )
    )

    add_body(story, styles, metadata["title"])

    add_table(
        story,
        styles,
        ["Report metadata", "Value"],
        [
            ["Report ID", metadata["id"]],
            ["Project ID", metadata["project_id"]],
            ["Report type",
             label(metadata["report_type"])],
            ["Source runs",
             metadata["source_run_ids"]],
            ["Assessment saved",
             metadata["created_at"]],
            ["Schema version",
             metadata["schema_version"]],
            ["Payload SHA-256",
             metadata["payload_hash"]],
            ["Payload integrity verified", True],
        ],
        [52 * mm, 116 * mm],
    )

    report_type = metadata["report_type"]

    add_executive_summary(
    story,
    styles,
    report_type,
    payload,
)

    if report_type == "evaluation":
        add_evaluation_sections(
            story, styles, payload
        )

    elif report_type == "comparison":
        add_comparison_sections(
            story, styles, payload
        )

    elif report_type == "readiness":
        add_readiness_sections(
            story, styles, payload
        )

    else:
        raise ValueError("Unsupported report type.")

    add_heading(
        story, styles, "Important interpretation notes"
    )

    add_body(
        story,
        styles,
        "This document is generated from a saved "
        "assessment snapshot. No evaluation was rerun "
        "during export. Automated judgments remain "
        "provisional and may contain errors.",
    )

    add_body(
        story,
        styles,
        "Missing evidence is not equivalent to a zero "
        "score. A successful integrity check does not "
        "establish factual correctness, statistical "
        "significance, or production safety.",
    )

    add_body(
        story,
        styles,
        "Refer to the JSON export for complete "
        "machine-readable assessment evidence.",
    )

    def page_footer(canvas, doc):
        canvas.saveState()

        canvas.setStrokeColor(BORDER)

        canvas.line(
            18 * mm,
            16 * mm,
            A4[0] - 18 * mm,
            16 * mm,
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(SLATE)

        canvas.drawString(
            18 * mm,
            11 * mm,
            f"RAG Quality Studio | Report #{report.id}",
        )

        canvas.drawRightString(
            A4[0] - 18 * mm,
            11 * mm,
            f"Page {doc.page}",
        )

        canvas.restoreState()

    document.build(
        story,
        onFirstPage=page_footer,
        onLaterPages=page_footer,
    )

    return buffer.getvalue()


def label(value):
    """Convert internal identifiers into readable report labels."""
    if value is None:
        return "Not evaluated"

    return str(value).replace("_", " ").strip().title()

