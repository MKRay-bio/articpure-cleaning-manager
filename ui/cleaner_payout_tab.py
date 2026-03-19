import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from utils.app_paths import get_reports_dir

from data.database import (
    DB_PATH,
    get_cleaner_payout_summary,
    mark_cleaner_jobs_paid,
    date_range_for,
    create_cleaner_payout_expense,
)


class CleanerPayoutTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.cleaner_map = {}
        self.include_tips_var = tk.IntVar(value=1)
        self.create_widgets()
        self.reload_cleaners()
        self.apply_period("month")

    # ---------- UI ----------
    def create_widgets(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)

        ttk.Label(top, text="Cleaner:").pack(side="left")
        self.cleaner_cb = ttk.Combobox(top, state="readonly", width=28)
        self.cleaner_cb.pack(side="left", padx=6)
        self.cleaner_cb.bind("<<ComboboxSelected>>", lambda _e: self.generate_report())

        ttk.Label(top, text="Period:").pack(side="left", padx=(12, 0))
        ttk.Button(top, text="Week", command=lambda: self.apply_period("week")).pack(side="left", padx=2)
        ttk.Button(top, text="Month", command=lambda: self.apply_period("month")).pack(side="left", padx=2)
        ttk.Button(top, text="Year", command=lambda: self.apply_period("year")).pack(side="left", padx=2)

        ttk.Checkbutton(
            top,
            text="Include tips",
            variable=self.include_tips_var,
            command=self.generate_report
        ).pack(side="left", padx=(12, 0))

        ttk.Button(top, text="🔄 Reload", command=self.reload_cleaners).pack(side="right", padx=4)
        ttk.Button(top, text="🧾 Export PDF", command=self.export_pdf).pack(side="right", padx=4)
        ttk.Button(top, text="✅ Mark Period Paid", command=self.mark_paid).pack(side="right", padx=4)
        ttk.Button(top, text="📊 Generate", command=self.generate_report).pack(side="right", padx=4)

        # Date range
        rng = ttk.Frame(self)
        rng.pack(fill="x", padx=8, pady=(0, 8))

        ttk.Label(rng, text="From").pack(side="left")
        self.from_entry = ttk.Entry(rng, width=12)
        self.from_entry.pack(side="left", padx=6)

        ttk.Label(rng, text="To").pack(side="left")
        self.to_entry = ttk.Entry(rng, width=12)
        self.to_entry.pack(side="left", padx=6)

        ttk.Button(rng, text="Apply Range", command=self.generate_report).pack(side="left", padx=8)

        self.cleaner_contact_lbl = ttk.Label(rng, text="", font=("Segoe UI", 10, "bold"))
        self.cleaner_contact_lbl.pack(side="right")

        # Report table
        columns = ("schedule_id", "date", "apartment", "rate", "tip", "paid")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=14)
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        self.tree.heading("schedule_id", text="Schedule ID")
        self.tree.heading("date", text="Date")
        self.tree.heading("apartment", text="Apartment")
        self.tree.heading("rate", text="Cleaner Rate (NOK)")
        self.tree.heading("tip", text="Tip (NOK)")
        self.tree.heading("paid", text="Paid?")

        self.tree.column("schedule_id", width=90, anchor="center")
        self.tree.column("date", width=120, anchor="center")
        self.tree.column("apartment", width=260, anchor="w")
        self.tree.column("rate", width=150, anchor="e")
        self.tree.column("tip", width=110, anchor="e")
        self.tree.column("paid", width=80, anchor="center")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=8, pady=(0, 8))

        self.jobs_total_label = ttk.Label(bottom, text="Jobs: 0.00 NOK", font=("Segoe UI", 10, "bold"))
        self.jobs_total_label.pack(side="left", padx=(0, 16))

        self.tips_total_label = ttk.Label(bottom, text="Tips: 0.00 NOK", font=("Segoe UI", 10, "bold"))
        self.tips_total_label.pack(side="left", padx=(0, 16))

        self.total_label = ttk.Label(bottom, text="Total: 0.00 NOK", font=("Segoe UI", 11, "bold"))
        self.total_label.pack(side="right")

    # ---------- Helpers ----------
    def apply_period(self, period: str):
        d1, d2 = date_range_for(period)
        self.from_entry.delete(0, tk.END)
        self.from_entry.insert(0, d1)
        self.to_entry.delete(0, tk.END)
        self.to_entry.insert(0, d2)
        self.generate_report()

    def reload_cleaners(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, COALESCE(email,''), COALESCE(phone,''), COALESCE(default_rate,0)
            FROM cleaners
            ORDER BY name
        """)
        rows = cur.fetchall()
        conn.close()

        self.cleaner_map.clear()
        display_names = []

        for cid, cname, email, phone, rate in rows:
            cname = (cname or "").strip()
            if not cname:
                continue
            self.cleaner_map[cname] = {
                "id": int(cid),
                "email": (email or "").strip(),
                "phone": (phone or "").strip(),
                "default_rate": float(rate or 0),
            }
            display_names.append(cname)

        self.cleaner_cb["values"] = display_names

        if display_names:
            current = self.cleaner_cb.get().strip()
            if current not in self.cleaner_map:
                self.cleaner_cb.set(display_names[0])
        else:
            self.cleaner_cb.set("")

        self._update_cleaner_contact()
        self.generate_report()

    def _selected_cleaner(self):
        name = self.cleaner_cb.get().strip()
        return self.cleaner_map.get(name)

    def _selected_cleaner_id(self):
        c = self._selected_cleaner()
        return int(c["id"]) if c else None

    def _update_cleaner_contact(self):
        c = self._selected_cleaner()
        if not c:
            self.cleaner_contact_lbl.config(text="")
            return

        email = c.get("email", "")
        phone = c.get("phone", "")
        parts = []
        if phone:
            parts.append(f"📞 {phone}")
        if email:
            parts.append(f"✉️ {email}")
        self.cleaner_contact_lbl.config(text=" | ".join(parts) if parts else "(no email/phone saved)")

    # ---------- Report ----------
    def generate_report(self):
        self._update_cleaner_contact()

        cleaner_id = self._selected_cleaner_id()
        if not cleaner_id:
            for r in self.tree.get_children():
                self.tree.delete(r)
            self.jobs_total_label.config(text="Jobs: 0.00 NOK")
            self.tips_total_label.config(text="Tips: 0.00 NOK")
            self.total_label.config(text="Total: 0.00 NOK")
            return

        date_from = self.from_entry.get().strip()
        date_to = self.to_entry.get().strip()
        include_tips = bool(self.include_tips_var.get())

        data = get_cleaner_payout_summary(cleaner_id, date_from, date_to, include_tips=include_tips)

        for r in self.tree.get_children():
            self.tree.delete(r)

        for schedule_id, d, apartment, rate, tip, paid in data["rows"]:
            shown_tip = float(tip or 0) if include_tips else 0.0
            self.tree.insert("", "end", values=(
                int(schedule_id),
                d,
                apartment,
                f"{float(rate or 0):.2f}",
                f"{shown_tip:.2f}",
                "Yes" if int(paid or 0) == 1 else "No",
            ))

        self.jobs_total_label.config(text=f"Jobs: {data['jobs_total']:.2f} NOK")
        self.tips_total_label.config(text=f"Tips: {data['tips_total']:.2f} NOK")
        self.total_label.config(text=f"Total: {data['grand_total']:.2f} NOK")

    def mark_paid(self):
        cleaner = self._selected_cleaner()
        if not cleaner:
            messagebox.showerror("Error", "Select a cleaner first.")
            return

        cleaner_id = int(cleaner["id"])
        cleaner_name = self.cleaner_cb.get().strip()
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        include_tips = bool(self.include_tips_var.get())

        if not messagebox.askyesno(
            "Confirm",
            f"Mark all jobs for this cleaner as paid from {d1} to {d2}?\n\n"
            f"This will also create an expense entry."
        ):
            return

        try:
            # 1) Create one expense entry for the cleaner payout
            expense_id = create_cleaner_payout_expense(
                cleaner_id=cleaner_id,
                cleaner_name=cleaner_name,
                date_from=d1,
                date_to=d2,
                include_tips=include_tips,
                payment_method="Bank",
            )

            # 2) Mark schedule jobs as paid
            updated = mark_cleaner_jobs_paid(cleaner_id, d1, d2)

            self.generate_report()

            if expense_id:
                messagebox.showinfo(
                    "Marked Paid",
                    f"{updated} job(s) marked as paid.\n\n"
                    f"Expense entry created (ID {expense_id})."
                )
            else:
                messagebox.showinfo(
                    "Marked Paid",
                    f"{updated} job(s) marked as paid.\n\n"
                    f"No expense entry was created because total payout was 0."
                )

        except Exception as e:
            messagebox.showerror("Error", f"Failed to mark cleaner payout as paid:\n{e}")

    def export_pdf(self):
        cleaner = self._selected_cleaner()
        if not cleaner:
            messagebox.showerror("Error", "Select a cleaner first.")
            return

        cleaner_name = self.cleaner_cb.get().strip()
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        include_tips = bool(self.include_tips_var.get())

        data = get_cleaner_payout_summary(cleaner["id"], d1, d2, include_tips=include_tips)

        reports_dir = get_reports_dir()
        path = str(reports_dir / "filename.pdf")
        
        c = canvas.Canvas(path, pagesize=A4)
        width, height = A4

        y = height - 50
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, y, "Cleaner Payout Report")
        y -= 20

        c.setFont("Helvetica", 10)
        c.drawString(40, y, f"Cleaner: {cleaner_name}")
        y -= 14
        c.drawString(40, y, f"Period: {d1} to {d2}")
        y -= 14
        c.drawString(40, y, f"Include Tips: {'Yes' if include_tips else 'No'}")
        y -= 20

        c.setFont("Helvetica-Bold", 10)
        c.drawString(40, y, "Date")
        c.drawString(120, y, "Apartment")
        c.drawRightString(420, y, "Rate")
        c.drawRightString(500, y, "Tip")
        c.drawRightString(560, y, "Paid")
        y -= 10
        c.line(40, y, 560, y)
        y -= 14

        c.setFont("Helvetica", 9)
        for schedule_id, d, apartment, rate, tip, paid in data["rows"]:
            shown_tip = float(tip or 0) if include_tips else 0.0
            c.drawString(40, y, str(d))
            c.drawString(120, y, str(apartment)[:34])
            c.drawRightString(420, y, f"{float(rate or 0):.2f}")
            c.drawRightString(500, y, f"{shown_tip:.2f}")
            c.drawRightString(560, y, "Yes" if int(paid or 0) == 1 else "No")
            y -= 14

            if y < 70:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 9)

        y -= 10
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, f"Jobs Total: {data['jobs_total']:.2f} NOK")
        y -= 14
        c.drawString(40, y, f"Tips Total: {data['tips_total']:.2f} NOK")
        y -= 14
        c.drawString(40, y, f"Grand Total: {data['grand_total']:.2f} NOK")

        c.save()
        messagebox.showinfo("Exported", f"Payout PDF exported:\n\n{path}")