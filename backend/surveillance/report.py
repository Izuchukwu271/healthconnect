from io import BytesIO

from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def summary_pdf(title, scope, rows):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, title)
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, y - 18, f"{scope}. Generated {timezone.now():%Y-%m-%d %H:%M}.")
    y -= 50
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, y, "Group")
    pdf.drawString(350, y, "Accepted reports")
    pdf.drawString(470, y, "Cases")
    pdf.line(50, y - 4, width - 50, y - 4)
    pdf.setFont("Helvetica", 11)
    for row in rows:
        y -= 20
        if y < 80:
            pdf.showPage()
            y = height - 60
        pdf.drawString(50, y, str(row["group"])[:48])
        pdf.drawString(350, y, str(row["reports"]))
        pdf.drawString(470, y, str(row["cases"]))
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(50, 40, "Aggregated counts only. Alerts are signals for human assessment, "
                           "not confirmed outbreaks.")
    pdf.save()
    return buffer.getvalue()
