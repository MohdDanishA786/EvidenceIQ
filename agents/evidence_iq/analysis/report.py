"""Render only validated source references into downloadable PDF reports."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def export_pdf(report):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph("EvidenceIQ report", styles["Title"])]
    for line in report.splitlines():
        if line.strip():
            story.append(Paragraph(escape(line[:5000]), styles["BodyText"]))
            story.append(Spacer(1, 5))
    SimpleDocTemplate(buffer).build(story)
    return buffer.getvalue()
