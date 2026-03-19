# ui/accounting_tab.py
import tkinter as tk
from tkinter import ttk, messagebox

from data.database import (
    date_range_for,
    get_profit_loss,
    get_vat_summary,
    get_input_vat_summary,
    list_income_invoices,
    list_expenses,
)


def _fmt_nok(x) -> str:
    try:
        return f"{float(x or 0):,.2f} NOK".replace(",", " ")
    except Exception:
        return "0.00 NOK"


class AccountingTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.period_var = tk.StringVar(value="month")
        self.only_paid_var = tk.IntVar(value=0)
        self._build_ui()
        self.apply_period("month")

    # ---------------- UI ----------------
    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Accounting", font=("Segoe UI", 14, "bold")).pack(side="left")

        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=12)

        ttk.Button(top, text="This Week", command=lambda: self.apply_period("week")).pack(side="left", padx=4)
        ttk.Button(top, text="This Month", command=lambda: self.apply_period("month")).pack(side="left", padx=4)
        ttk.Button(top, text="This Year", command=lambda: self.apply_period("year")).pack(side="left", padx=4)

        ttk.Checkbutton(
            top,
            text="Only paid (cash basis)",
            variable=self.only_paid_var,
            command=self.refresh,
        ).pack(side="left", padx=(16, 0))

        ttk.Button(top, text="🔄 Refresh", command=self.refresh).pack(side="right")

        # Range selection
        rng = ttk.LabelFrame(self, text="Date range")
        rng.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Label(rng, text="From (YYYY-MM-DD)").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        self.from_entry = ttk.Entry(rng, width=14)
        self.from_entry.grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(rng, text="To (YYYY-MM-DD)").grid(row=0, column=2, sticky="w", padx=8, pady=6)
        self.to_entry = ttk.Entry(rng, width=14)
        self.to_entry.grid(row=0, column=3, sticky="w", padx=8, pady=6)

        ttk.Button(rng, text="Apply Range", command=self.refresh).grid(row=0, column=4, sticky="w", padx=10, pady=6)

        rng.columnconfigure(5, weight=1)

        # Summary
        summary = ttk.LabelFrame(self, text="Summary")
        summary.pack(fill="x", padx=10, pady=(0, 10))

        self.lbl_income = ttk.Label(summary, text="Income: —", font=("Segoe UI", 11, "bold"))
        self.lbl_expense = ttk.Label(summary, text="Expenses: —", font=("Segoe UI", 11, "bold"))
        self.lbl_profit = ttk.Label(summary, text="Profit: —", font=("Segoe UI", 11, "bold"))
        self.lbl_vat_out = ttk.Label(summary, text="VAT Out (2700): —")
        self.lbl_vat_in = ttk.Label(summary, text="VAT In (2710): —")

        self.lbl_income.grid(row=0, column=0, sticky="w", padx=10, pady=6)
        self.lbl_expense.grid(row=0, column=1, sticky="w", padx=10, pady=6)
        self.lbl_profit.grid(row=0, column=2, sticky="w", padx=10, pady=6)
        self.lbl_vat_out.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))
        self.lbl_vat_in.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 8))

        summary.columnconfigure(3, weight=1)

        # Split: Income + Expenses
        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        income_box = ttk.LabelFrame(paned, text="Income (Invoices)")
        expense_box = ttk.LabelFrame(paned, text="Expenses")
        paned.add(income_box, weight=1)
        paned.add(expense_box, weight=1)

        # Income table
        self.income_tree = ttk.Treeview(
            income_box,
            columns=("id", "invoice_no", "date", "apartment", "net", "vat", "total", "paid"),
            show="headings",
            height=14,
        )
        self.income_tree.pack(fill="both", expand=True, padx=8, pady=8)

        self._setup_cols(
            self.income_tree,
            [
                ("id", "ID", 70, "center"),
                ("invoice_no", "Invoice No", 110, "w"),
                ("date", "Date", 100, "center"),
                ("apartment", "Apartment", 220, "w"),
                ("net", "Net", 100, "e"),
                ("vat", "VAT", 90, "e"),
                ("total", "Total", 100, "e"),
                ("paid", "Paid", 70, "center"),
            ],
        )

        self.income_tree.bind("<Double-1>", lambda _e: self._open_selected_invoice())

        # Expense table
        self.expense_tree = ttk.Treeview(
            expense_box,
            columns=("id", "date", "supplier", "description", "apartment", "net", "vat", "total", "paid"),
            show="headings",
            height=14,
        )
        self.expense_tree.pack(fill="both", expand=True, padx=8, pady=8)

        self._setup_cols(
            self.expense_tree,
            [
                ("id", "ID", 70, "center"),
                ("date", "Date", 100, "center"),
                ("supplier", "Supplier", 140, "w"),
                ("description", "Description", 260, "w"),
                ("apartment", "Apartment", 180, "w"),
                ("net", "Net", 100, "e"),
                ("vat", "VAT", 90, "e"),
                ("total", "Total", 100, "e"),
                ("paid", "Paid", 70, "center"),
            ],
        )

        self.expense_tree.bind("<Double-1>", lambda _e: self._open_selected_expense())

    def _setup_cols(self, tree: ttk.Treeview, cols):
        for key, title, width, anchor in cols:
            tree.heading(key, text=title)
            tree.column(key, width=width, anchor=anchor)

    # ---------------- Period / Refresh ----------------
    def apply_period(self, period: str):
        self.period_var.set(period)
        d1, d2 = date_range_for(period)
        self.from_entry.delete(0, tk.END)
        self.from_entry.insert(0, d1)
        self.to_entry.delete(0, tk.END)
        self.to_entry.insert(0, d2)
        self.refresh()

    def refresh(self):
        date_from = self.from_entry.get().strip()
        date_to = self.to_entry.get().strip()
        only_paid = bool(self.only_paid_var.get())

        # Summary (ledger-based)
        income, expense, profit = get_profit_loss(date_from, date_to)
        vat_out = get_vat_summary(date_from, date_to)
        vat_in = get_input_vat_summary(date_from, date_to)

        self.lbl_income.config(text=f"Income: {_fmt_nok(income)}")
        self.lbl_expense.config(text=f"Expenses: {_fmt_nok(expense)}")
        self.lbl_profit.config(text=f"Profit: {_fmt_nok(profit)}")
        self.lbl_vat_out.config(text=f"VAT Out (2700): {_fmt_nok(vat_out)}")
        self.lbl_vat_in.config(text=f"VAT In (2710): {_fmt_nok(vat_in)}")

        # Drilldown tables
        self._load_income(date_from, date_to, only_paid)
        self._load_expenses(date_from, date_to, only_paid)

    # ---------------- Load tables ----------------
    def _load_income(self, date_from: str, date_to: str, only_paid: bool):
        for r in self.income_tree.get_children():
            self.income_tree.delete(r)

        rows = list_income_invoices(date_from, date_to, only_paid=only_paid)

        for (iid, inv_no, inv_date, apt, net, vat, total, paid) in rows:
            self.income_tree.insert(
                "",
                "end",
                iid=str(int(iid)),
                values=(
                    int(iid),
                    inv_no or "—",
                    inv_date or "",
                    apt or "",
                    f"{float(net or 0):.2f}",
                    f"{float(vat or 0):.2f}",
                    f"{float(total or 0):.2f}",
                    "Yes" if int(paid or 0) == 1 else "No",
                ),
            )

    def _load_expenses(self, date_from: str, date_to: str, only_paid: bool):
        for r in self.expense_tree.get_children():
            self.expense_tree.delete(r)

        rows = list_expenses(date_from, date_to, only_paid=only_paid)

        for (eid, exp_date, supplier, desc, apt, net, vat, total, paid) in rows:
            self.expense_tree.insert(
                "",
                "end",
                iid=str(int(eid)),
                values=(
                    int(eid),
                    exp_date or "",
                    supplier or "",
                    desc or "",
                    apt or "",
                    f"{float(net or 0):.2f}",
                    f"{float(vat or 0):.2f}",
                    f"{float(total or 0):.2f}",
                    "Yes" if int(paid or 0) == 1 else "No",
                ),
            )

    # ---------------- Navigation helpers ----------------
    def _find_tab_by_classname(self, classname: str):
        root = self.winfo_toplevel()
        tabs = getattr(root, "tabs", None)
        if not tabs:
            return None, None

        for tab_id in tabs.tabs():
            w = tabs.nametowidget(tab_id)
            if w.__class__.__name__ == classname:
                return tabs, w
        return tabs, None

    def _open_selected_invoice(self):
        sel = self.income_tree.selection()
        if not sel:
            return
        try:
            invoice_id = int(sel[0])
        except Exception:
            return

        tabs, invoice_tab = self._find_tab_by_classname("InvoiceTab")
        if not tabs or not invoice_tab:
            messagebox.showinfo("Info", "Invoice tab not found.")
            return

        tabs.select(invoice_tab)

        # Optional selection support (you added earlier in Step 3.1)
        if hasattr(invoice_tab, "select_invoice_by_id"):
            invoice_tab.select_invoice_by_id(invoice_id)

    def _open_selected_expense(self):
        sel = self.expense_tree.selection()
        if not sel:
            return
        try:
            expense_id = int(sel[0])
        except Exception:
            return

        tabs, exp_tab = self._find_tab_by_classname("ExpensesTab")
        if not tabs or not exp_tab:
            messagebox.showinfo("Info", "Expenses tab not found.")
            return

        tabs.select(exp_tab)

        # Optional selection support (we can add next)
        if hasattr(exp_tab, "select_expense_by_id"):
            exp_tab.select_expense_by_id(expense_id)