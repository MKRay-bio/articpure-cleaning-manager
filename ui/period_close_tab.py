# ui/period_close_tab.py
import os
import csv
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from utils.saft_exporter import export_saft_xml
from utils.app_paths import get_reports_dir

from data.database import (
    date_range_for,
    get_profit_loss,
    get_vat_summary,
    get_input_vat_summary,
    list_income_invoices,
    list_expenses,
    lock_period,
    unlock_period,
    list_locked_periods,
)


def _fmt(x):
    try:
        return f"{float(x or 0):,.2f}".replace(",", " ")
    except Exception:
        return "0.00"


class PeriodCloseTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.period_var = tk.StringVar(value="month")
        self._build_ui()
        self._apply_period()
        self._load_locked()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Period Close", font=("Segoe UI", 14, "bold")).pack(side="left")
        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=12)

        ttk.Label(top, text="Quick range:").pack(side="left")
        cb = ttk.Combobox(top, state="readonly", width=10, textvariable=self.period_var, values=["week", "month", "year"])
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_period())

        ttk.Button(top, text="🔄 Refresh", command=self._refresh_all).pack(side="right")

        rng = ttk.LabelFrame(self, text="Date range")
        rng.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Label(rng, text="From").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        self.from_entry = ttk.Entry(rng, width=14)
        self.from_entry.grid(row=0, column=1, padx=8, pady=6, sticky="w")

        ttk.Label(rng, text="To").grid(row=0, column=2, padx=8, pady=6, sticky="w")
        self.to_entry = ttk.Entry(rng, width=14)
        self.to_entry.grid(row=0, column=3, padx=8, pady=6, sticky="w")

        ttk.Label(rng, text="Label (optional)").grid(row=0, column=4, padx=8, pady=6, sticky="w")
        self.label_entry = ttk.Entry(rng, width=24)
        self.label_entry.grid(row=0, column=5, padx=8, pady=6, sticky="w")

        ttk.Button(rng, text="Apply", command=self._refresh_all).grid(row=0, column=6, padx=8, pady=6, sticky="w")

        actions = ttk.Frame(self)
        actions.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Button(actions, text="🔒 Lock This Period", command=self._lock).pack(side="left", padx=4)
        ttk.Button(actions, text="🧾 Export PDF Report", command=self._export_pdf).pack(side="left", padx=4)
        ttk.Button(actions, text="📤 Export CSV (Income+Expenses)", command=self._export_csv).pack(side="left", padx=4)
        ttk.Button(actions, text="🇳🇴 Export SAF-T", command=self._export_saft).pack(side="left", padx=4)

        # Summary box
        self.summary = tk.Text(self, height=8)
        self.summary.pack(fill="x", padx=10, pady=(0, 10))

        # Locked periods list
        box = ttk.LabelFrame(self, text="Locked Periods")
        box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tree = ttk.Treeview(box, columns=("id", "label", "from", "to", "locked_at"), show="headings", height=10)
        for c, t, w in [
            ("id", "ID", 70),
            ("label", "Label", 260),
            ("from", "From", 120),
            ("to", "To", 120),
            ("locked_at", "Locked At", 160),
        ]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        self.tree.column("id", anchor="center")
        self.tree.column("from", anchor="center")
        self.tree.column("to", anchor="center")
        self.tree.column("locked_at", anchor="center")
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)

        ttk.Button(box, text="🔓 Unlock Selected", command=self._unlock_selected).pack(anchor="w", padx=8, pady=(0, 8))

    def _apply_period(self):
        d1, d2 = date_range_for(self.period_var.get())
        self.from_entry.delete(0, tk.END)
        self.from_entry.insert(0, d1)
        self.to_entry.delete(0, tk.END)
        self.to_entry.insert(0, d2)
        self.label_entry.delete(0, tk.END)
        self.label_entry.insert(0, f"{self.period_var.get().title()} {d1} → {d2}")
        self._refresh_all()

    def _refresh_all(self):
        self._refresh_summary()
        self._load_locked()

    def _refresh_summary(self):
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        income, expense, profit = get_profit_loss(d1, d2)
        vat_out = get_vat_summary(d1, d2)
        vat_in = get_input_vat_summary(d1, d2)

        inv_rows = list_income_invoices(d1, d2, only_paid=False)
        exp_rows = list_expenses(d1, d2, only_paid=False)

        self.summary.delete("1.0", tk.END)
        self.summary.insert(tk.END, f"PERIOD SUMMARY\n")
        self.summary.insert(tk.END, f"Range: {d1} → {d2}\n\n")
        self.summary.insert(tk.END, f"Income (ledger):  {_fmt(income)} NOK\n")
        self.summary.insert(tk.END, f"Expenses (ledger): {_fmt(expense)} NOK\n")
        self.summary.insert(tk.END, f"Profit (ledger):  {_fmt(profit)} NOK\n\n")
        self.summary.insert(tk.END, f"VAT OUT (2700):   {_fmt(vat_out)} NOK\n")
        self.summary.insert(tk.END, f"VAT IN  (2710):   {_fmt(vat_in)} NOK\n\n")
        self.summary.insert(tk.END, f"Invoices in range: {len(inv_rows)}\n")
        self.summary.insert(tk.END, f"Expenses in range: {len(exp_rows)}\n")

    def _export_saft(self):
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()

        try:
            path = export_saft_xml(d1, d2)
            messagebox.showinfo("SAF-T Export", f"SAF-T file created:\n\n{path}")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    def _load_locked(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for pid, label, d1, d2, locked_at in list_locked_periods():
            self.tree.insert("", "end", iid=str(pid), values=(pid, label, d1, d2, locked_at))

    def _lock(self):
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        label = self.label_entry.get().strip()

        if not d1 or not d2:
            messagebox.showerror("Error", "Please set From/To dates.")
            return

        pid = lock_period(d1, d2, label)
        self._load_locked()
        messagebox.showinfo("Locked", f"Period locked ✅ (ID {pid})")

    def _unlock_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showerror("Error", "Select a locked period first.")
            return
        pid = int(sel[0])
        if not messagebox.askyesno("Confirm", f"Unlock period ID {pid}?"):
            return
        unlock_period(pid)
        self._load_locked()

    def _export_csv(self):
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        reports_dir = get_reports_dir()
        path = str(reports_dir / "filename.pdf")

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        inv_path = os.path.join("reports", f"income_invoices_{d1}_to_{d2}_{stamp}.csv".replace(":", "-"))
        exp_path = os.path.join("reports", f"expenses_{d1}_to_{d2}_{stamp}.csv".replace(":", "-"))

        inv_rows = list_income_invoices(d1, d2, only_paid=False)
        exp_rows = list_expenses(d1, d2, only_paid=False)

        with open(inv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["invoice_id", "invoice_no", "invoice_date", "apartment", "net", "vat", "total", "paid"])
            for r in inv_rows:
                w.writerow(r)

        with open(exp_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["expense_id", "expense_date", "supplier", "description", "apartment", "net", "vat", "total", "paid"])
            for r in exp_rows:
                w.writerow(r)

        messagebox.showinfo("Exported", f"CSV exported ✅\n\n{inv_path}\n{exp_path}")

    def _export_pdf(self):
        d1 = self.from_entry.get().strip()
        d2 = self.to_entry.get().strip()
        label = self.label_entry.get().strip()

        reports_dir = get_reports_dir()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"period_report_{d1}_to_{d2}_{stamp}.pdf".replace(":", "-")
        path = str(reports_dir / filename)

        income, expense, profit = get_profit_loss(d1, d2)
        vat_out = get_vat_summary(d1, d2)
        vat_in = get_input_vat_summary(d1, d2)

        inv_rows = list_income_invoices(d1, d2, only_paid=False)[:200]
        exp_rows = list_expenses(d1, d2, only_paid=False)[:200]

        c = canvas.Canvas(path, pagesize=A4)
        width, height = A4
        y = height - 50

        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, y, "Period Report")
        y -= 18

        c.setFont("Helvetica", 10)
        c.drawString(40, y, f"Label: {label}")
        y -= 14
        c.drawString(40, y, f"Range: {d1} → {d2}")
        y -= 18

        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, f"Income:  {_fmt(income)} NOK")
        y -= 14
        c.drawString(40, y, f"Expenses: {_fmt(expense)} NOK")
        y -= 14
        c.drawString(40, y, f"Profit:  {_fmt(profit)} NOK")
        y -= 18

        c.setFont("Helvetica", 10)
        c.drawString(40, y, f"VAT OUT (2700): {_fmt(vat_out)} NOK   |   VAT IN (2710): {_fmt(vat_in)} NOK")
        y -= 22

        # Invoices
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, f"Invoices (top {len(inv_rows)}):")
        y -= 14
        c.setFont("Helvetica", 9)
        for (iid, inv_no, inv_date, apt, net, vat, total, paid) in inv_rows:
            line = f"#{iid} {inv_no} | {inv_date} | {apt} | total {float(total or 0):.2f} | paid {paid}"
            c.drawString(40, y, line[:120])
            y -= 12
            if y < 80:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 9)

        y -= 10
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, f"Expenses (top {len(exp_rows)}):")
        y -= 14
        c.setFont("Helvetica", 9)
        for (eid, exp_date, supplier, desc, apt, net, vat, total, paid) in exp_rows:
            line = f"#{eid} {exp_date} | {supplier} | {desc} | total {float(total or 0):.2f} | paid {paid}"
            c.drawString(40, y, line[:120])
            y -= 12
            if y < 80:
                c.showPage()
                y = height - 50
                c.setFont("Helvetica", 9)

        c.save()
        messagebox.showinfo("Exported", f"PDF exported ✅\n\n{path}")