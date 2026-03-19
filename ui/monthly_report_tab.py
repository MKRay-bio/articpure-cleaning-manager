import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from data.database import DB_PATH
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import os
import datetime
from utils.app_paths import get_reports_dir


VAT_RATE = 0.25


class MonthlyReportTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()

    def create_widgets(self):
        top = ttk.Frame(self)
        top.pack(pady=10)

        ttk.Label(top, text="Month (MM)").grid(row=0, column=0, padx=5)
        ttk.Label(top, text="Year (YYYY)").grid(row=0, column=2, padx=5)

        self.month_entry = ttk.Entry(top, width=5)
        self.year_entry = ttk.Entry(top, width=8)

        self.month_entry.grid(row=0, column=1)
        self.year_entry.grid(row=0, column=3)

        ttk.Button(top, text="Generate Report", command=self.generate).grid(
            row=0, column=4, padx=10
        )

        self.result = tk.Text(self, height=12)
        self.result.pack(fill="both", expand=True, padx=10, pady=10)

    def generate(self):
        month = self.month_entry.get().zfill(2)
        year = self.year_entry.get()

        if not month or not year:
            messagebox.showerror("Error", "Enter month and year")
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
            SELECT COUNT(*), SUM(500)
            FROM invoices
            WHERE strftime('%Y-%m', cleaning_date) = ?
        """, (f"{year}-{month}",))

        count, net_total = cur.fetchone()
        conn.close()

        if not net_total:
            net_total = 0

        vat = net_total * VAT_RATE
        gross = net_total + vat

        self.result.delete("1.0", "end")
        self.result.insert("end", f"""
MONTHLY BILLING REPORT
------------------------
Month: {month}/{year}

Invoices: {count}
Net Total: {net_total:.2f} NOK
VAT (25%): {vat:.2f} NOK
------------------------
TOTAL: {gross:.2f} NOK
""")

        self.export_pdf(month, year, count, net_total, vat, gross)

    def export_pdf(self, month, year, count, net, vat, total):
        reports_dir = get_reports_dir()

        filename = f"Monthly_Report_{year}_{month}.pdf"
        path = str(reports_dir / filename)

        c = canvas.Canvas(path, pagesize=A4)
        c.setFont("Helvetica", 12)

        y = 800
        lines = [
            f"Monthly Billing Report {month}/{year}",
            "",
            f"Invoices: {count}",
            f"Net Total: {net:.2f} NOK",
            f"VAT (25%): {vat:.2f} NOK",
            "",
            f"TOTAL: {total:.2f} NOK",
            "",
            f"Generated: {datetime.date.today()}",
        ]

        for line in lines:
            c.drawString(50, y, line)
            y -= 20

        c.save()

        messagebox.showinfo("Exported", f"Report saved:\n\n{path}")