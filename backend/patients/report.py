from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def result_pdf(req):
    """PDF of a validated result (the module's generated document)."""
    result, specimen, patient = req.result, req.specimen, req.patient
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, "Laboratory Result Report")
    pdf.setFont("Helvetica", 11)
    y -= 22
    pdf.drawString(50, y, req.facility.name)
    pdf.line(50, y - 8, width - 50, y - 8)
    rows = [
        ("Request", req.request_number), ("Patient", patient.full_name),
        ("Patient ID", patient.patient_number),
        ("Date of birth", patient.date_of_birth.isoformat()), ("Sex", patient.sex),
        ("Test", req.test_name), ("Specimen", specimen.specimen_type),
        ("Collected", specimen.collected_at.strftime("%Y-%m-%d %H:%M")),
        ("Result", f"{result.value} {result.unit}".strip()),
        ("Reference range", result.reference_range or "-"),
        ("Notes", result.notes or "-"),
        ("Recorded by", result.recorded_by.username),
        ("Validated by", result.validated_by.username),
        ("Validated at", result.validated_at.strftime("%Y-%m-%d %H:%M")),
    ]
    y -= 36
    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, label)
        pdf.setFont("Helvetica", 11)
        pdf.drawString(180, y, str(value)[:70])
        y -= 20
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(50, 50, "Confidential. Computer-generated report, valid without signature.")
    pdf.save()
    return buffer.getvalue()
