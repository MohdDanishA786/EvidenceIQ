"""Regenerate the two binary fictional demo documents."""
from pathlib import Path
from openpyxl import Workbook
from reportlab.pdfgen import canvas

folder = Path(__file__).parent
pdf = canvas.Canvas(str(folder / "Annual_Report.pdf"))
pdf.drawString(72, 740, "Fictional Acme Analytics Annual Report")
pdf.drawString(72, 720, "Reported annual revenue: INR 50 crore.")
pdf.save()
book = Workbook()
sheet = book.active
sheet.title = "Financial Records"
sheet.append(["Metric", "Amount", "Unit"])
sheet.append(["Annual revenue", 45, "INR crore"])
book.save(folder / "Financial_Records.xlsx")
