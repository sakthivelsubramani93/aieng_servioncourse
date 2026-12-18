"""Generates kb/customer_data_handling.pdf (3 pages) so we can demonstrate PAGE-level citations. Needs: pip install reportlab"""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

st = getSampleStyleSheet()
out = Path(__file__).resolve().parent.parent / "kb" / "customer_data_handling.pdf"
doc = SimpleDocTemplate(str(out), pagesize=A4, title="Customer Data Handling Standard")
pages = [
    ("Customer Data Handling Standard", [
        ("Data classification", "Northwind classifies information as Public, Internal, Confidential or Restricted. Customer personal data is always Restricted. Access to Restricted data is limited to named employees with a business need, and every access is logged and reviewed quarterly."),
        ("Encryption", "Restricted data must be encrypted in transit with TLS 1.2 or higher and encrypted at rest with AES-256. Encryption keys are rotated every 12 months.")]),
    (None, [
        ("Retention and deletion", "After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted. Backups containing the data are purged within a further 35 days. Deletion requests from customers are completed within 30 days."),
        ("Data export", "Customers can export their data at any time in CSV or JSON format from the admin console. Exports of more than 10 GB are prepared within 3 business days.")]),
    (None, [
        ("Breach notification", "Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery. The notification describes the nature of the breach, the data affected and the mitigation steps taken. Regulators are notified where required by law."),
        ("Subprocessors", "Northwind publishes the list of subprocessors on its trust page and gives customers 30 days notice before adding a new one.")]),
]
flow = []
for i, (title, sections) in enumerate(pages):
    if i: flow.append(PageBreak())
    if title: flow.append(Paragraph(title, st["Title"]))
    for h, body in sections:
        flow += [Paragraph(h, st["Heading2"]), Paragraph(body, st["BodyText"]), Spacer(1, 12)]
doc.build(flow)
print("wrote", out)
