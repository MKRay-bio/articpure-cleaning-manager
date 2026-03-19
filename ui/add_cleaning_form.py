# ui/add_cleaning_form.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from datetime import date
from data.database import DB_PATH
from utils.email_sender import send_invoice_email

class AddCleaningForm(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("Add Cleaning")
        self.geometry("360x500")
        self.resizable(False, False)

        self.create_widgets()
        self.load_apartments()

    def create_widgets(self):
        padx, pady = 10, 5

        ttk.Label(self, text="Apartment").pack(padx=padx, pady=pady)
        self.apartment_cb = ttk.Combobox(self, state="readonly")
        self.apartment_cb.pack(padx=padx, pady=pady, fill="x")

        ttk.Label(self, text="Date (YYYY-MM-DD)").pack(padx=padx, pady=pady)
        self.date_entry = ttk.Entry(self)
        self.date_entry.pack(padx=padx, pady=pady, fill="x")
        self.date_entry.insert(0, str(date.today()))

        ttk.Label(self, text="Cleaning Type").pack(padx=padx, pady=pady)
        self.type_cb = ttk.Combobox(self, state="readonly")
        self.type_cb["values"] = ["Regular", "Full", "Deep", "Maintenance"]
        self.type_cb.current(0)
        self.type_cb.pack(padx=padx, pady=pady, fill="x")

        ttk.Label(self, text="Quantity").pack(padx=padx, pady=pady)
        self.qty_entry = ttk.Entry(self)
        self.qty_entry.insert(0, "1")
        self.qty_entry.pack(padx=padx, pady=pady, fill="x")

        ttk.Label(self, text="Unit Price (NOK)").pack(padx=padx, pady=pady)
        self.price_entry = ttk.Entry(self)
        self.price_entry.insert(0, "500")
        self.price_entry.pack(padx=padx, pady=pady, fill="x")

        ttk.Label(self, text="VAT %").pack(padx=padx, pady=pady)
        self.vat_entry = ttk.Entry(self)
        self.vat_entry.insert(0, "12")
        self.vat_entry.pack(padx=padx, pady=pady, fill="x")

        ttk.Label(self, text="Notes").pack(padx=padx, pady=pady)
        self.notes_entry = ttk.Entry(self)
        self.notes_entry.pack(padx=padx, pady=pady, fill="x")

        ttk.Button(self, text="Save", command=self.save_cleaning).pack(pady=15)

    def load_apartments(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(apartments)")
        cols = [c[1] for c in cur.fetchall()]
        if "email" in cols:
            cur.execute("SELECT id,name,email FROM apartments")
        else:
            cur.execute("SELECT id,name,NULL FROM apartments")
        apartments = cur.fetchall()
        conn.close()

        self.apt_map = {name: (id, email) for id, name, email in apartments}
        self.apartment_cb["values"] = list(self.apt_map.keys())

    def save_cleaning(self):
        if not self.apartment_cb.get():
            messagebox.showerror("Error", "Select apartment")
            return

        try:
            qty = float(self.qty_entry.get())
            unit_price = float(self.price_entry.get())
            vat_percent = float(self.vat_entry.get())
        except ValueError:
            messagebox.showerror("Error", "Quantity, price and VAT must be numbers")
            return

        apt_id, email = self.apt_map[self.apartment_cb.get()]
        clean_date = self.date_entry.get()
        cleaning_type = self.type_cb.get()
        notes = self.notes_entry.get()

        subtotal = qty * unit_price
        vat_amount = round(subtotal * vat_percent / 100, 2)
        total = round(subtotal + vat_amount, 2)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO cleaning_schedule (apartment_id, cleaning_date, notes)
            VALUES (?, ?, ?)
        """, (apt_id, clean_date, notes))

        cur.execute("""
            INSERT INTO invoices
            (apartment_id, cleaning_date, cleaning_type, amount, vat, total)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (apt_id, clean_date, cleaning_type, subtotal, vat_amount, total))
        invoice_id = cur.lastrowid
        conn.commit()

        # PDF generation
        os.makedirs("invoices", exist_ok=True)
        pdf_path = f"invoices/Invoice_{invoice_id}_{clean_date}.pdf"
        self.generate_pdf(pdf_path, invoice_id, apt_id, cleaning_type, qty, unit_price, subtotal, vat_percent, vat_amount, total)
        cur.execute("UPDATE invoices SET pdf_path=? WHERE id=?", (pdf_path, invoice_id))
        conn.commit()
        conn.close()

        # Auto email
        if email:
            try:
                send_invoice_email(to_email=email, pdf_path=pdf_path,
                                   subject="Your Cleaning Invoice",
                                   body=f"Cleaning type: {cleaning_type}\nTotal: {total} NOK\nInvoice attached.")
            except Exception as e:
                messagebox.showwarning("Email Failed", str(e))

        self.parent.draw_calendar()
        self.destroy()

    def generate_pdf(self, path, invoice_id, apt_id, cleaning_type, qty, unit_price, subtotal, vat_percent, vat_amount, total):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT name,address FROM apartments WHERE id=?", (apt_id,))
        apartment = cur.fetchone()
        conn.close()

        c = canvas.Canvas(path, pagesize=A4)
        width, height = A4

        # Company Info
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, height-40, "YOUR COMPANY NAME")
        c.setFont("Helvetica", 10)
        c.drawString(40, height-60, "Street Address")
        c.drawString(40, height-75, "City, Country")
        c.drawString(40, height-90, "Phone: +47 XXXXXXXX")
        c.drawString(40, height-105, "Email: company@email.com")

        # Invoice Header
        c.setFont("Helvetica-Bold", 20)
        c.drawRightString(width-40, height-40, "INVOICE")
        c.setFont("Helvetica", 10)
        c.drawRightString(width-40, height-70, f"Invoice No: {invoice_id}")
        c.drawRightString(width-40, height-85, f"Invoice Date: {date.today()}")
        c.drawRightString(width-40, height-100, f"Due Date: {date.today()}")

        # Bill To
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, height-140, "Bill To:")
        c.setFont("Helvetica", 10)
        c.drawString(40, height-155, apartment[0])
        if apartment[1]:
            c.drawString(40, height-170, apartment[1])

        # Table Header
        y = height-200
        c.setFont("Helvetica-Bold", 10)
        headers = ["Description","Qty","Unit","Price","Amount"]
        x = [40, 300, 340, 400, 470]
        for h, px in zip(headers,x): c.drawString(px,y,h)
        c.line(40,y-5,width-40,y-5)
        y -= 25

        # Table Row
        c.setFont("Helvetica", 10)
        c.drawString(40,y,f"{cleaning_type} Cleaning")
        c.drawString(300,y,str(qty))
        c.drawString(340,y,"Job")
        c.drawString(400,y,f"{unit_price:.2f}")
        c.drawString(470,y,f"{subtotal:.2f}")

        # Totals
        y -= 40
        c.drawRightString(450,y,"Subtotal:")
        c.drawRightString(520,y,f"{subtotal:.2f} NOK")
        y -= 20
        c.drawRightString(450,y,f"VAT ({vat_percent}%):")
        c.drawRightString(520,y,f"{vat_amount:.2f} NOK")
        y -= 25
        c.setFont("Helvetica-Bold",11)
        c.drawRightString(450,y,"TOTAL:")
        c.drawRightString(520,y,f"{total:.2f} NOK")
        c.save()
