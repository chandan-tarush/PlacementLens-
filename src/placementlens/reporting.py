"""Generate local, evidence-labelled PDF summaries from selected records."""
from __future__ import annotations

from datetime import datetime
from html import escape
from io import BytesIO
import os
from pathlib import Path
from collections.abc import Sequence
import uuid

import pandas as pd

from . import analysis as az

ROOT = Path(__file__).resolve().parents[2]
REPORT_SECTIONS = (
    "CTC distribution",
    "Top recorded recruiters",
    "Historical observations",
    "Data completeness",
)


def _text(value: object) -> str:
    if value is None or pd.isna(value):
        return "Unavailable"
    return escape(str(value))


def _number(value: object, decimals: int = 1) -> str:
    if value is None or pd.isna(value):
        return "Unavailable"
    return f"{value:,.{decimals}f}"


def report_pdf(
    df: pd.DataFrame,
    version_id: int,
    title: str = "PlacementLens evidence report",
    sections: Sequence[str] | None = None,
) -> Path:
    """Create a multi-section PDF; raise an actionable error if export fails."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError as exc:
        raise RuntimeError(
            "PDF export needs ReportLab. Install requirements.txt in the active Python environment."
        ) from exc

    selected_sections = set(REPORT_SECTIONS if sections is None else sections)
    unknown_sections = selected_sections - set(REPORT_SECTIONS)
    if unknown_sections:
        raise ValueError(
            f"Unsupported report sections: {', '.join(sorted(unknown_sections))}"
        )

    folder = ROOT / "data" / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now()
    filename = f"placementlens_{stamp:%Y%m%d_%H%M%S_%f}_{uuid.uuid4().hex[:8]}.pdf"
    path = folder / filename
    content = BytesIO()

    background = colors.HexColor("#081522")
    accent = colors.HexColor("#087F78")
    border = colors.HexColor("#CED8E0")
    muted = colors.HexColor("#526473")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="PlacementLensTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        alignment=TA_LEFT,
        textColor=background,
        spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="PlacementLensSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=accent,
        spaceBefore=5 * mm,
        spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="PlacementLensBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=background,
    ))
    styles.add(ParagraphStyle(
        name="PlacementLensSmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=muted,
    ))
    styles.add(ParagraphStyle(
        name="PlacementLensTableHeader",
        parent=styles["PlacementLensBody"],
        fontName="Helvetica-Bold",
        textColor=colors.white,
    ))

    def table(rows: list[list[object]], widths: list[float]) -> Table:
        formatted = []
        for row_number, row in enumerate(rows):
            cell_style = (
                styles["PlacementLensTableHeader"]
                if row_number == 0
                else styles["PlacementLensBody"]
            )
            formatted.append([
                Paragraph(_text(value), cell_style) for value in row
            ])
        result = Table(formatted, colWidths=widths, repeatRows=1, hAlign="LEFT")
        result.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), background),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, border),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6F8")]),
        ]))
        return result

    summary = az.metrics(df)
    story = [
        Paragraph(_text(title), styles["PlacementLensTitle"]),
        Paragraph(
            "PlacementLens evidence report · Dataset version "
            f"{version_id} · Generated {stamp:%Y-%m-%d %H:%M}",
            styles["PlacementLensSmall"],
        ),
        Spacer(1, 3 * mm),
        Paragraph(
            "Local analytical summary of the selected records. This is not an official "
            "ranking or forecast. Missing values are not treated as zero; salary "
            "statistics use individual CTC records only.",
            styles["PlacementLensBody"],
        ),
        Paragraph("Outcome summary", styles["PlacementLensSection"]),
    ]

    outcome_rows = [
        ["Measure", "Value"],
        ["Records", f"{summary['records']:,}"],
        ["Placed students/records", f"{summary['placed']:,}"],
        ["Eligible students/records", _text(summary["eligible"])],
        ["Placement rate", (
            f"{summary['placement_rate']:.1f}%"
            if summary["placement_rate"] is not None
            else "Unavailable"
        )],
        ["Recorded recruiters", f"{summary['recruiters']:,}"],
        ["CTC records", f"{summary['salary_count']:,}"],
        ["Median CTC (LPA)", _number(summary["median"], 2)],
    ]
    story.append(table(outcome_rows, [90 * mm, 85 * mm]))

    salaries = az.ctc(df)
    if "CTC distribution" in selected_sections and not salaries.empty:
        values = pd.to_numeric(salaries.salary_lpa, errors="coerce").dropna()
        story.extend([
            Paragraph("CTC distribution", styles["PlacementLensSection"]),
            table([
                ["Statistic", "LPA"],
                ["Mean", _number(values.mean(), 2)],
                ["25th percentile", _number(values.quantile(0.25), 2)],
                ["Median", _number(values.median(), 2)],
                ["75th percentile", _number(values.quantile(0.75), 2)],
                ["Highest recorded", _number(values.max(), 2)],
                ["Potential IQR outliers (retained)", f"{len(az.outliers(df)):,}"],
            ], [90 * mm, 85 * mm]),
        ])

    recruiters = az.grouped(df, "company").head(12)
    if "Top recorded recruiters" in selected_sections and not recruiters.empty:
        story.extend([
            Paragraph("Top recorded recruiters", styles["PlacementLensSection"]),
            table(
                [["Company", "Placed records", "Offers", "Median CTC (LPA)"]]
                + [
                    [
                        row.company,
                        f"{int(row.records):,}",
                        _number(row.offers, 0),
                        _number(row["median"], 2),
                    ]
                    for _, row in recruiters.iterrows()
                ],
                [65 * mm, 37 * mm, 30 * mm, 43 * mm],
            ),
        ])

    trend = az.trend(df)
    if "Historical observations" in selected_sections and not trend.empty:
        story.extend([
            Paragraph("Historical observations", styles["PlacementLensSection"]),
            table(
                [["Year", "Placement rate", "Median CTC (LPA)", "Recruiters", "Offers"]]
                + [
                    [
                        int(row.year),
                        (
                            f"{row.placement_rate:.1f}%"
                            if pd.notna(row.placement_rate)
                            else "Unavailable"
                        ),
                        _number(row["median"], 2),
                        f"{int(row.recruiters):,}",
                        _number(row.offers, 0),
                    ]
                    for _, row in trend.iterrows()
                ],
                [20 * mm, 32 * mm, 38 * mm, 28 * mm, 55 * mm],
            ),
        ])

    if "Data completeness" in selected_sections:
        completeness = az.evidence(df).sort_values("coverage")
        story.extend([
            Paragraph("Data completeness", styles["PlacementLensSection"]),
            table(
                [["Field", "Records present", "Completeness"]]
                + [
                    [
                        row.field,
                        f"{len(df) - int(row.missing):,} / {len(df):,}",
                        f"{row.coverage:.1f}%",
                    ]
                    for _, row in completeness.iterrows()
                ],
                [70 * mm, 55 * mm, 50 * mm],
            ),
        ])
    story.extend([
        Spacer(1, 4 * mm),
        Paragraph(
            "Method: placement rate uses placed students among eligible students where "
            "both signals are available. Identified students are counted once. Offers "
            "are separate from students. Figures describe only this selected version.",
            styles["PlacementLensSmall"],
        ),
    ])

    def page_footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setStrokeColor(border)
        canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(muted)
        canvas.drawString(18 * mm, 9 * mm, f"PlacementLens · Dataset v{version_id}")
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        content,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=str(title),
        author="PlacementLens",
    )
    document.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    temporary_path = folder / f".{filename}.tmp"
    try:
        temporary_path.write_bytes(content.getvalue())
        os.replace(temporary_path, path)
    except OSError:
        temporary_path.unlink(missing_ok=True)
        raise
    return path
