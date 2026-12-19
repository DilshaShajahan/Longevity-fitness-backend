"""PDF rendering for assessment reports (ReportLab). Operates on a plain snapshot."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.ai.schemas import AssessmentSnapshot

COMPANY = "Longevity Health Pvt. Ltd."
BRAND = colors.HexColor("#0B5D4B")
LIGHT = colors.HexColor("#EAF4F1")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], textColor=BRAND, fontSize=20, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=base["Normal"], textColor=colors.grey, alignment=1, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], textColor=BRAND, spaceBefore=12, spaceAfter=6),
        "body": ParagraphStyle("b", parent=base["BodyText"], leading=14, spaceAfter=4),
        "bullet": ParagraphStyle("bl", parent=base["BodyText"], leading=14, leftIndent=14, bulletIndent=4),
        "label": ParagraphStyle("l", parent=base["BodyText"], fontName="Helvetica-Bold"),
    }


def _kv_table(rows, styles, col_widths):
    data = [[Paragraph(escape(k), styles["label"]), Paragraph(escape(str(v)), styles["body"])] for k, v in rows]
    table = Table(data, colWidths=col_widths)
    table.setStyle(
        TableStyle(
            [
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _summary_flowables(summary: str, styles):
    flowables = []
    for raw in summary.splitlines():
        line = raw.strip()
        if not line:
            continue
        text = escape(line)
        if line.startswith("- "):
            flowables.append(Paragraph(escape(line[2:]), styles["bullet"], bulletText="\u2022"))
        elif line.endswith(":") and len(line) < 40:
            flowables.append(Paragraph(f"<b>{text}</b>", styles["body"]))
        else:
            flowables.append(Paragraph(text, styles["body"]))
    return flowables


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(20 * mm, 12 * mm, f"{COMPANY} - Confidential health information")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_report_pdf(snapshot: AssessmentSnapshot, summary: str, generated_at: datetime) -> bytes:
    """Render the assessment report and return the PDF as bytes."""
    styles = _styles()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=f"Fitness Assessment Report #{snapshot.assessment_id}",
        author=COMPANY,
    )
    widths = [55 * mm, 115 * mm]

    story = [
        Paragraph(escape(COMPANY), styles["title"]),
        Paragraph("Fitness Assessment Report", styles["sub"]),
        Paragraph("Client details", styles["h2"]),
        _kv_table(
            [
                ("Client", snapshot.client_name),
                ("Age", snapshot.client_age if snapshot.client_age is not None else "n/a"),
                ("Trainer", snapshot.trainer_name or "n/a"),
                ("Assessed on", snapshot.assessed_at.strftime("%d %b %Y, %H:%M %Z").strip()),
                ("Assessment ID", snapshot.assessment_id),
            ],
            styles,
            widths,
        ),
        Paragraph("Measurements", styles["h2"]),
        _kv_table(
            [
                ("Weight", f"{snapshot.weight_kg} kg"),
                ("Height", f"{snapshot.height_cm} cm"),
                ("BMI", f"{snapshot.bmi} ({snapshot.bmi_category})"),
                ("Body fat", f"{snapshot.body_fat_percentage} %"),
                ("Muscle mass", f"{snapshot.muscle_mass_kg} kg ({snapshot.muscle_percentage} % of body weight)"),
            ],
            styles,
            widths,
        ),
        Paragraph("Summary", styles["h2"]),
        *_summary_flowables(summary, styles),
    ]
    if snapshot.notes:
        story += [Paragraph("Trainer notes", styles["h2"]), Paragraph(escape(snapshot.notes), styles["body"])]
    story += [Spacer(1, 8 * mm), Paragraph(f"Generated on {generated_at.strftime('%d %b %Y, %H:%M %Z').strip()}", styles["sub"])]

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
