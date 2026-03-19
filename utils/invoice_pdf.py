# utils/invoice_pdf.py
import os
import sqlite3
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from data.database import DB_PATH, get_company_settings, ensure_invoice_identifiers
from utils.resource_path import resource_path


def generate_invoice_pdf(invoice_id: int) -> str:
    """
    Generates a professional PDF for an invoice.
    Uses invoice_no for the filename and prints KID + bank details if available.
    Returns the pdf_path.
    """
    # Ensure identifiers exist (invoice_date/due_date/invoice_no/kid)
    invoice_no, kid, invoice_date, due_date = ensure_invoice_identifiers(int(invoice_id))

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT
            i.cleaning_date,
            i.cleaning_type,
            i.qty,
            i.unit,
            i.unit_price,
            i.net_amount,
            i.vat_percent,
            i.vat,
            i.total,
            a.name,
            a.address
        FROM invoices i
        JOIN apartments a ON i.apartment_id = a.id
        WHERE i.id=?
    """, (invoice_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise ValueError("Invoice not found")

    cleaning_date, cleaning_type, qty, unit, unit_price, net, vat_percent, vat, total, apt_name, apt_address = row

    qty = float(qty or 1)
    unit_price = float(unit_price or 0)
    net = float(net or 0)
    vat = float(vat or 0)
    total = float(total or 0)
    vat_percent = float(vat_percent or 0)

    # settings
    s = get_company_settings() or {}
    company_name = (s.get("company_name") or "Articpure").strip()
    tagline = (s.get("company_tagline") or "Cleaning & Maintenance Services").strip()
    company_email = (s.get("company_email") or "").strip()
    company_phone = (s.get("company_phone") or "").strip()
    company_address = (s.get("company_address") or "").strip()
    org_no = (s.get("org_no") or "").strip()
    bank_account = (s.get("bank_account") or "").strip()

    os.makedirs("invoices", exist_ok=True)
    filename = f"Invoice_{invoice_no or invoice_id}.pdf"
    pdf_path = os.path.join("invoices", filename)

    width, height = A4
    c = canvas.Canvas(pdf_path, pagesize=A4)

    # --- Logo ---
    logo_path = resource_path("assets/logo.png")
    if os.path.exists(logo_path):
        c.drawImage(logo_path, 40, height - 110, width=70, height=70, mask="auto")

    # --- Company block (left) ---
    c.setFont("Helvetica-Bold", 18)
    c.drawString(130, height - 60, company_name)

    c.setFont("Helvetica", 10)
    y = height - 80
    if tagline:
        c.drawString(130, y, tagline)
        y -= 14

    # Address multiline
    if company_address:
        for line in company_address.splitlines():
            c.drawString(130, y, line.strip())
            y -= 12

    # Contact line
    contact_line = " | ".join([x for x in [company_phone, company_email] if x])
    if contact_line:
        c.drawString(130, y, contact_line)
        y -= 12

    if org_no:
        c.drawString(130, y, f"Org no: {org_no}")
        y -= 12

    # --- Header (right) ---
    c.setFont("Helvetica-Bold", 22)
    c.drawRightString(width - 40, height - 60, "INVOICE")

    c.setFont("Helvetica", 10)
    c.drawRightString(width - 40, height - 80, f"Invoice No: {invoice_no}")
    c.drawRightString(width - 40, height - 95, f"Invoice Date: {invoice_date}")
    c.drawRightString(width - 40, height - 110, f"Due Date: {due_date}")

    # --- Bill to ---
    y = height - 160
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "Bill To:")

    c.setFont("Helvetica", 10)
    c.drawString(40, y - 20, str(apt_name or ""))
    c.drawString(40, y - 35, str(apt_address or ""))

    # --- Table ---
    y -= 80
    c.setFont("Helvetica-Bold", 10)
    headers = ["Description", "Qty", "Unit", "Unit Price", "Amount"]
    xs = [40, 280, 330, 395, 480]
    for h, x in zip(headers, xs):
        c.drawString(x, y, h)
    c.line(40, y - 5, width - 40, y - 5)

    y -= 25
    c.setFont("Helvetica", 10)
    desc = f"{cleaning_type or 'Cleaning'} service ({cleaning_date})"
    c.drawString(40, y, desc)
    c.drawString(280, y, f"{qty:g}")
    c.drawString(330, y, str(unit or "Job"))
    c.drawString(395, y, f"{unit_price:.2f}")
    c.drawString(480, y, f"{net:.2f}")

    # --- Totals ---
    y -= 60
    c.drawRightString(450, y, "Net:")
    c.drawRightString(520, y, f"{net:.2f} NOK")

    y -= 18
    c.drawRightString(450, y, f"VAT ({vat_percent:g}%):")
    c.drawRightString(520, y, f"{vat:.2f} NOK")

    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(450, y, "TOTAL:")
    c.drawRightString(520, y, f"{total:.2f} NOK")

    # --- Norwegian payment box ---
    box_y = 120
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, box_y + 60, "Payment information")

    c.setFont("Helvetica", 10)
    c.drawString(40, box_y + 42, f"Amount: {total:.2f} NOK")
    c.drawString(40, box_y + 28, f"Due date: {due_date}")

    if bank_account:
        c.drawString(40, box_y + 14, f"Bank account: {bank_account}")
    if kid:
        c.drawString(40, box_y, f"KID: {kid}")

    # footer
    c.setFont("Helvetica", 9)
    c.drawString(40, 40, f"Generated: {datetime.date.today()}  •  {company_name}")

    c.save()

    # store pdf path (and keep identifiers stable)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        UPDATE invoices
        SET pdf_path=?, invoice_no=?, kid=?, invoice_date=?, due_date=?
        WHERE id=?
    """, (pdf_path, invoice_no, kid, invoice_date, due_date, invoice_id))
    conn.commit()
    conn.close()

    return pdf_path
