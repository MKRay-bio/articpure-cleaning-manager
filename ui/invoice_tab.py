# ui/invoice_tab.py
import os
import sys
import sqlite3
import datetime
from datetime import timedelta
import tkinter as tk
from tkinter import ttk, messagebox

from data.database import (
    DB_PATH,
    post_invoice_to_ledger,
    post_payment_to_ledger,
    get_company_settings,
)
from data.database import is_date_locked, delete_journal_by_source
from utils.email_sender import send_invoice_email
from utils.invoice_pdf import generate_invoice_pdf
from data.database import ensure_invoice_identifiers
from data.database import is_date_locked


def open_file_cross_platform(path: str) -> None:
    if not path or not os.path.exists(path):
        raise FileNotFoundError("File not found")

    if os.name == "nt":
        os.startfile(path)  # type: ignore[attr-defined]
        return

    import subprocess
    if sys.platform == "darwin":
        subprocess.run(["open", path], check=False)
    else:
        subprocess.run(["xdg-open", path], check=False)


class InvoiceTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.preview_vars = {}
        self.create_widgets()
        self.load_invoices()

    # ---------------- UI Layout ----------------
    def create_widgets(self):
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(10, 6), padx=10)

        ttk.Button(actions, text="📄 Generate PDF", command=self.generate_pdf).pack(side="left", padx=4)
        ttk.Button(actions, text="📧 Send Email", command=self.send_email).pack(side="left", padx=4)
        ttk.Button(actions, text="🔁 Resend Email", command=self.resend_email).pack(side="left", padx=4)
        ttk.Button(actions, text="📂 Open PDF", command=self.open_pdf).pack(side="left", padx=4)
        ttk.Button(actions, text="✅ Mark Paid", command=self.mark_paid).pack(side="left", padx=4)
        ttk.Button(actions, text="🗑 Delete", command=self.delete_invoice).pack(side="left", padx=4)
        ttk.Button(actions, text="🔄 Refresh", command=self.load_invoices).pack(side="right", padx=4)

        # ===== Filters row =====
        filters = ttk.LabelFrame(self, text="Filters")
        filters.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Label(filters, text="Search").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(filters, textvariable=self.search_var, width=30)
        self.search_entry.grid(row=0, column=1, sticky="w", padx=8, pady=6)
        self.search_entry.bind("<Return>", lambda _e: self.apply_filters())

        ttk.Label(filters, text="Month").grid(row=0, column=2, sticky="w", padx=8, pady=6)
        self.month_var = tk.StringVar(value="All")
        self.month_cb = ttk.Combobox(filters, state="readonly", textvariable=self.month_var, width=10)
        self.month_cb["values"] = ["All"] + [f"{m:02d}" for m in range(1, 13)]
        self.month_cb.grid(row=0, column=3, sticky="w", padx=8, pady=6)

        ttk.Label(filters, text="Year").grid(row=0, column=4, sticky="w", padx=8, pady=6)
        self.year_var = tk.StringVar(value="All")
        self.year_cb = ttk.Combobox(filters, state="readonly", textvariable=self.year_var, width=10)
        current_year = datetime.date.today().year
        self.year_cb["values"] = ["All"] + [str(y) for y in range(current_year - 5, current_year + 2)]
        self.year_cb.grid(row=0, column=5, sticky="w", padx=8, pady=6)

        ttk.Label(filters, text="Paid").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        self.paid_var = tk.StringVar(value="All")
        self.paid_cb = ttk.Combobox(filters, state="readonly", textvariable=self.paid_var, width=14)
        self.paid_cb["values"] = ["All", "Paid", "Unpaid"]
        self.paid_cb.grid(row=1, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(filters, text="Sent").grid(row=1, column=2, sticky="w", padx=8, pady=6)
        self.sent_var = tk.StringVar(value="All")
        self.sent_cb = ttk.Combobox(filters, state="readonly", textvariable=self.sent_var, width=14)
        self.sent_cb["values"] = ["All", "Sent", "Not Sent"]
        self.sent_cb.grid(row=1, column=3, sticky="w", padx=8, pady=6)

        ttk.Button(filters, text="Clear", command=self.clear_filters).grid(row=1, column=4, sticky="e", padx=8, pady=6)
        ttk.Button(filters, text="Apply", command=self.apply_filters).grid(row=1, column=5, sticky="e", padx=8, pady=6)

        filters.columnconfigure(1, weight=1)
        filters.columnconfigure(5, weight=1)

        # ===== Split area =====
        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=3)
        paned.add(right, weight=2)

        # ✅ INCLUDE "Sent" COLUMN HERE
        columns = ("ID", "Invoice No", "Apartment", "Date", "Type", "Net", "VAT", "Total", "Sent", "Paid")
        self.tree = ttk.Treeview(left, columns=columns, show="headings", height=14)
        self.tree.pack(fill="both", expand=True)

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=110)

        self.tree.column("ID", width=60, anchor="center")
        self.tree.column("Date", width=100, anchor="center")
        self.tree.column("Apartment", width=220)
        self.tree.column("Type", width=160)
        self.tree.column("Sent", width=70, anchor="center")
        self.tree.column("Paid", width=70, anchor="center")

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.update_preview())
        self.tree.bind("<Double-1>", lambda _e: self.open_pdf())

        # ===== Preview panel =====
        preview = ttk.LabelFrame(right, text="Invoice Preview")
        preview.pack(fill="both", expand=True)

        def add_field(label, key):
            row = ttk.Frame(preview)
            row.pack(fill="x", padx=10, pady=5)
            ttk.Label(row, text=label, width=16).pack(side="left")
            var = tk.StringVar(value="")
            ttk.Label(row, textvariable=var, font=("Segoe UI", 10, "bold")).pack(side="left", fill="x", expand=True)
            self.preview_vars[key] = var

        add_field("Invoice ID:", "id")
        add_field("Invoice No:", "invoice_no")
        add_field("Apartment:", "apartment_name")
        add_field("Cleaning Date:", "cleaning_date")
        add_field("Invoice Date:", "invoice_date")
        add_field("Due Date:", "due_date")
        add_field("Type:", "cleaning_type")
        add_field("Net:", "net_amount")
        add_field("VAT:", "vat")
        add_field("Total:", "total")
        add_field("Customer Email:", "customer_email")
        add_field("Sent:", "sent")
        add_field("Paid:", "paid")
        add_field("PDF:", "pdf_path")

        quick = ttk.Frame(preview)
        quick.pack(fill="x", padx=10, pady=(10, 6))
        ttk.Button(quick, text="📄 PDF", command=self.generate_pdf).pack(side="left", padx=4)
        ttk.Button(quick, text="📧 Email", command=self.send_email).pack(side="left", padx=4)
        ttk.Button(quick, text="📂 Open", command=self.open_pdf).pack(side="left", padx=4)
        ttk.Button(quick, text="✅ Paid", command=self.mark_paid).pack(side="left", padx=4)

        util = ttk.Frame(preview)
        util.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(util, text="📋 Copy Email", command=self.copy_customer_email).pack(side="left", padx=4)
        ttk.Button(util, text="📋 Copy Invoice Text", command=self.copy_invoice_text).pack(side="left", padx=4)

        self.preview_hint = ttk.Label(preview, text="Select an invoice to see details →", foreground="#555")
        self.preview_hint.pack(anchor="w", padx=10, pady=(0, 10))

    # ---------------- Helpers ----------------
    def get_selected_invoice(self):
        selected = self.tree.selection()
        if not selected:
            return None
        return int(self.tree.item(selected[0])["values"][0])

    def _get_invoice_row(self, invoice_id: int):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT
                i.id,
                COALESCE(i.invoice_no,''),
                i.apartment_id,
                a.name,
                a.email,
                i.cleaning_date,
                i.cleaning_type,
                i.qty,
                i.unit,
                i.unit_price,
                i.net_amount,
                i.vat_percent,
                i.vat,
                i.total,
                i.pdf_path,
                i.sent,
                i.paid,
                i.invoice_date,
                i.due_date
            FROM invoices i
            JOIN apartments a ON i.apartment_id = a.id
            WHERE i.id=?
        """, (invoice_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            return None

        return {
            "id": row[0],
            "invoice_no": row[1] or "",
            "apartment_id": row[2],
            "apartment_name": row[3] or "",
            "customer_email": (row[4] or "").strip(),
            "cleaning_date": row[5] or "",
            "cleaning_type": row[6] or "",
            "qty": float(row[7] or 1),
            "unit": row[8] or "Job",
            "unit_price": float(row[9] or 0),
            "net_amount": float(row[10] or 0),
            "vat_percent": float(row[11] or 0),
            "vat": float(row[12] or 0),
            "total": float(row[13] or 0),
            "pdf_path": row[14] or "",
            "sent": int(row[15] or 0),
            "paid": int(row[16] or 0),
            "invoice_date": row[17] or "",
            "due_date": row[18] or "",
        }
    def _get_invoice_effective_date(self, invoice_id: int) -> str:
        """
        Returns invoice_date if set, otherwise cleaning_date, else ''.
        """
        import sqlite3
        from data.database import DB_PATH

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT COALESCE(invoice_date,''), COALESCE(cleaning_date,'')
            FROM invoices
            WHERE id=?
        """, (int(invoice_id),))
        row = cur.fetchone()
        conn.close()

        if not row:
            return ""
        invoice_date, cleaning_date = row
        return (invoice_date or cleaning_date or "").strip()
    def _ensure_invoice_dates(self, invoice_id: int):
        s = get_company_settings() or {}
        try:
            terms_days = int(float(s.get("payment_terms_days", "14") or 14))
        except ValueError:
            terms_days = 14

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT invoice_date, due_date FROM invoices WHERE id=?", (invoice_id,))
        row = cur.fetchone()

        invoice_date = row[0] if row and row[0] else str(datetime.date.today())
        due_date = row[1] if row and row[1] else ""

        if not due_date:
            inv_dt = datetime.date.fromisoformat(invoice_date)
            due_date = str(inv_dt + timedelta(days=terms_days))

        cur.execute("UPDATE invoices SET invoice_date=?, due_date=? WHERE id=?",
                    (invoice_date, due_date, invoice_id))
        conn.commit()
        conn.close()
        return invoice_date, due_date

    def _save_pdf_path(self, invoice_id: int, pdf_path: str):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE invoices SET pdf_path=? WHERE id=?", (pdf_path, invoice_id))
        conn.commit()
        conn.close()

    def _mark_sent(self, invoice_id: int):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE invoices SET sent=1 WHERE id=?", (invoice_id,))
        conn.commit()
        conn.close()

    # ---------------- Preview ----------------
    def update_preview(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            for v in self.preview_vars.values():
                v.set("")
            self.preview_hint.config(text="Select an invoice to see details →")
            return

        inv = self._get_invoice_row(invoice_id)
        if not inv:
            return

        inv_date, due_date = self._ensure_invoice_dates(invoice_id)
        inv["invoice_date"] = inv_date
        inv["due_date"] = due_date

        self.preview_vars["id"].set(str(inv["id"]))
        self.preview_vars["invoice_no"].set(inv["invoice_no"])
        self.preview_vars["apartment_name"].set(inv["apartment_name"])
        self.preview_vars["cleaning_date"].set(inv["cleaning_date"])
        self.preview_vars["invoice_date"].set(inv["invoice_date"])
        self.preview_vars["due_date"].set(inv["due_date"])
        self.preview_vars["cleaning_type"].set(inv["cleaning_type"])
        self.preview_vars["net_amount"].set(f'{inv["net_amount"]:.2f} NOK')
        self.preview_vars["vat"].set(f'{inv["vat"]:.2f} NOK')
        self.preview_vars["total"].set(f'{inv["total"]:.2f} NOK')
        self.preview_vars["customer_email"].set(inv["customer_email"] or "(missing)")
        self.preview_vars["sent"].set("Yes" if inv["sent"] == 1 else "No")
        self.preview_vars["paid"].set("Yes" if inv["paid"] == 1 else "No")
        self.preview_vars["pdf_path"].set(inv["pdf_path"] or "(not generated)")
        self.preview_hint.config(text="")

    def copy_customer_email(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Select an invoice first.")
            return
        inv = self._get_invoice_row(invoice_id)
        if not inv or not inv["customer_email"]:
            messagebox.showerror("Error", "No customer email found for this invoice.")
            return
        self.clipboard_clear()
        self.clipboard_append(inv["customer_email"])
        messagebox.showinfo("Copied", "Customer email copied to clipboard ✅")

    def copy_invoice_text(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Select an invoice first.")
            return
        inv = self._get_invoice_row(invoice_id)
        if not inv:
            return

        inv_date, due_date = self._ensure_invoice_dates(invoice_id)

        s = get_company_settings() or {}
        company_name = s.get("company_name", "Articpure") or "Articpure"
        bank = (s.get("bank_account", "") or "").strip()
        org = (s.get("org_no", "") or "").strip()

        lines = [
            f"{company_name} - Invoice #{inv['id']} ({inv['invoice_no']})",
            f"Apartment: {inv['apartment_name']}",
            f"Cleaning date: {inv['cleaning_date']}",
            f"Invoice date: {inv_date}",
            f"Due date: {due_date}",
            f"Type: {inv['cleaning_type']}",
            f"Net: {inv['net_amount']:.2f} NOK",
            f"VAT: {inv['vat']:.2f} NOK",
            f"Total: {inv['total']:.2f} NOK",
        ]
        if bank:
            lines.append(f"Bank: {bank}")
        if org:
            lines.append(f"Org no: {org}")

        text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", "Invoice text copied to clipboard ✅")

    # ---------------- Filters ----------------
    def clear_filters(self):
        self.search_var.set("")
        self.month_var.set("All")
        self.year_var.set("All")
        self.paid_var.set("All")
        self.sent_var.set("All")
        self.load_invoices()

    def apply_filters(self):
        self.load_invoices()

    # ---------------- Load Invoices ----------------
    def load_invoices(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        search = (self.search_var.get() or "").strip()
        month = self.month_var.get()
        year = self.year_var.get()
        paid = self.paid_var.get()
        sent = self.sent_var.get()

        where = []
        params = []

        if search:
            where.append("(CAST(i.id AS TEXT) LIKE ? OR a.name LIKE ? OR i.cleaning_type LIKE ? OR COALESCE(i.invoice_no,'') LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like, like])

        if year != "All":
            where.append("substr(i.cleaning_date, 1, 4) = ?")
            params.append(year)
        if month != "All":
            where.append("substr(i.cleaning_date, 6, 2) = ?")
            params.append(month)

        if paid == "Paid":
            where.append("COALESCE(i.paid,0) = 1")
        elif paid == "Unpaid":
            where.append("COALESCE(i.paid,0) = 0")

        if sent == "Sent":
            where.append("COALESCE(i.sent,0) = 1")
        elif sent == "Not Sent":
            where.append("COALESCE(i.sent,0) = 0")

        sql = """
            SELECT
                i.id,
                COALESCE(i.invoice_no,''),
                a.name,
                i.cleaning_date,
                i.cleaning_type,
                i.net_amount,
                i.vat,
                i.total,
                COALESCE(i.sent,0),
                COALESCE(i.paid,0)
            FROM invoices i
            JOIN apartments a ON i.apartment_id = a.id
        """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY i.cleaning_date DESC, i.id DESC"

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(sql, params)

        rows = cur.fetchall()
        conn.close()

        for row in rows:
            invoice_id = int(row[0])
            invoice_no = row[1] or ""

            if not invoice_no:
                ensure_invoice_identifiers(invoice_id)
                conn2 = sqlite3.connect(DB_PATH)
                c2 = conn2.cursor()
                c2.execute("SELECT COALESCE(invoice_no,'') FROM invoices WHERE id=?", (invoice_id,))
                invoice_no = c2.fetchone()[0] or ""
                conn2.close()

            net = float(row[5] or 0)
            vat = float(row[6] or 0)
            total = float(row[7] or 0)
            sent_txt = "Yes" if int(row[8] or 0) == 1 else "No"
            paid_txt = "Yes" if int(row[9] or 0) == 1 else "No"

            self.tree.insert("", "end", values=(
                invoice_id,
                invoice_no,
                row[2],
                row[3],
                row[4],
                f"{net:.2f}",
                f"{vat:.2f}",
                f"{total:.2f}",
                sent_txt,
                paid_txt
            ))

        self.update_preview()

    # ======================================================
    # 📄 Generate PDF
    # ======================================================
    def generate_pdf(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            return
        try:
            pdf_path = generate_invoice_pdf(int(invoice_id))
        except Exception as e:
            messagebox.showerror("PDF Error", str(e))
            return

        try:
            post_invoice_to_ledger(int(invoice_id))
        except Exception as e:
            messagebox.showwarning("Accounting Warning", f"PDF created, but ledger posting failed:\n{e}")

        messagebox.showinfo("Success", f"PDF Generated:\n{pdf_path}")
        self.load_invoices()

    # ======================================================
    # 📂 Open PDF
    # ======================================================
    def open_pdf(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Please select an invoice first.")
            return

        inv = self._get_invoice_row(invoice_id)
        if not inv:
            messagebox.showerror("Error", "Invoice not found.")
            return

        pdf_path = inv.get("pdf_path")
        if not pdf_path or not os.path.exists(pdf_path):
            if not messagebox.askyesno("PDF Missing", "PDF not found. Generate it now?"):
                return
            self.generate_pdf()
            inv = self._get_invoice_row(invoice_id)
            pdf_path = inv.get("pdf_path") if inv else None

        try:
            open_file_cross_platform(pdf_path)
        except Exception as e:
            messagebox.showerror("Open PDF Error", str(e))

    # ======================================================
    # 📧 Send Email (AUTO PDF if missing)
    # ======================================================
    def send_email(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Please select an invoice first.")
            return

        inv = self._get_invoice_row(invoice_id)
        if not inv:
            messagebox.showerror("Error", "Invoice not found.")
            return

        self._ensure_invoice_dates(invoice_id)

        if not inv["customer_email"]:
            messagebox.showerror("Error", "Apartment has no email saved.")
            return

        pdf_path = inv["pdf_path"]
        if not pdf_path or not os.path.exists(pdf_path):
            try:
                pdf_path = generate_invoice_pdf(int(invoice_id))
                self._save_pdf_path(invoice_id, pdf_path)
            except Exception as e:
                messagebox.showerror("PDF Error", f"Could not generate PDF:\n{e}")
                return

        try:
            post_invoice_to_ledger(int(invoice_id))
        except Exception:
            pass

        s = get_company_settings() or {}
        company_name = s.get("company_name", "Articpure") or "Articpure"

        subject = f"Invoice #{invoice_id} - {company_name}"
        body = f"Hello,\n\nPlease find your invoice attached.\n\nThank you,\n{company_name}\n"

        try:
            send_invoice_email(
                to_email=inv["customer_email"],
                subject=subject,
                body=body,
                pdf_path=pdf_path
            )
        except Exception as e:
            messagebox.showwarning("Email Failed", str(e))
            return

        self._mark_sent(invoice_id)
        messagebox.showinfo("Success", "Invoice Email Sent!")
        self.load_invoices()

    def resend_email(self):
        self.send_email()

    # ======================================================
# ✅ Mark Paid
# ======================================================
    def mark_paid(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Please select an invoice first.")
            return

        # Lock check
        d = self._get_invoice_effective_date(invoice_id)
        if d and is_date_locked(d):
            messagebox.showerror("Locked", f"Invoice is in a locked period ({d}). Unlock the period to edit.")
            return

        if not messagebox.askyesno("Confirm", f"Mark invoice #{invoice_id} as PAID?"):
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE invoices SET paid=1 WHERE id=?", (invoice_id,))
        conn.commit()
        conn.close()

        try:
            post_payment_to_ledger(int(invoice_id))
        except Exception as e:
            messagebox.showwarning("Accounting Warning", f"Invoice marked paid, but ledger posting failed:\n{e}")

        messagebox.showinfo("Success", f"Invoice #{invoice_id} marked as PAID ✅")
        self.load_invoices()

    # ======================================================
# 🗑 Delete
# ======================================================
    def delete_invoice(self):
        invoice_id = self.get_selected_invoice()
        if not invoice_id:
            messagebox.showerror("Error", "Please select an invoice first.")
            return

        # Lock check
        d = self._get_invoice_effective_date(invoice_id)
        if d and is_date_locked(d):
            messagebox.showerror("Locked", f"Invoice is in a locked period ({d}). Unlock the period to edit.")
            return

        if not messagebox.askyesno("Confirm", "Delete this invoice permanently?"):
            return

        inv = self._get_invoice_row(invoice_id)
        if inv and inv.get("pdf_path") and os.path.exists(inv["pdf_path"]):
            try:
                os.remove(inv["pdf_path"])
            except Exception:
                pass

        try:
            delete_journal_by_source("invoice", int(invoice_id))
            delete_journal_by_source("payment", int(invoice_id))
        except Exception:
            pass

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("DELETE FROM invoices WHERE id=?", (invoice_id,))
        conn.commit()
        conn.close()

        messagebox.showinfo("Deleted", "Invoice deleted successfully.")
        self.load_invoices()