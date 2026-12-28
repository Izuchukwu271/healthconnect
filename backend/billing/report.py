from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def receipt_pdf(payment):
    bill, request = payment.bill, payment.bill.request
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, "Payment Receipt")
    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y - 22, payment.facility.name)
    pdf.line(50, y - 30, width - 50, y - 30)
    method = "Cash" if payment.method == "cash" else \
        f"Mobile Money ({payment.operator.upper()}) {payment.payer_phone}"
    rows = [
        ("Receipt no.", payment.receipt_number), ("Date", payment.updated_at.strftime("%Y-%m-%d %H:%M")),
        ("Lab request", request.request_number), ("Patient ID", request.patient.patient_number),
        ("Service", request.test_name), ("Amount paid", f"{bill.amount:,} XAF".replace(",", " ")),
        ("Method", method), ("Received by", payment.created_by.username),
    ]
    y -= 62
    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, label)
        pdf.setFont("Helvetica", 11)
        pdf.drawString(180, y, str(value)[:70])
        y -= 22
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(50, 50, "Thank you. Computer-generated receipt, valid without signature.")
    pdf.save()
    return buffer.getvalue()
