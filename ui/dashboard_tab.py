# ui/dashboard_tab.py
import tkinter as tk
from tkinter import ttk
import sqlite3
from datetime import date

from data.database import DB_PATH, date_range_for


def _fmt_nok(x) -> str:
    try:
        return f"{float(x or 0):,.2f} NOK".replace(",", " ")
    except Exception:
        return "0.00 NOK"


class DashboardTab(ttk.Frame):
    """
    A high-level overview:
      - Today: scheduled/completed
      - Alerts: unpaid invoices, open issues
      - This period: revenue, expenses, net
      - Quality: avg rating, low ratings
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.period_var = tk.StringVar(value="month")
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # Top bar
        top = ttk.Frame(self)
        top.pack(fill="x", padx=12, pady=10)

        ttk.Label(top, text="Dashboard", font=("Segoe UI", 16, "bold")).pack(side="left")

        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=12)

        ttk.Label(top, text="Period:").pack(side="left")
        period_cb = ttk.Combobox(
            top,
            state="readonly",
            width=10,
            textvariable=self.period_var,
            values=["week", "month", "year"],
        )
        period_cb.pack(side="left", padx=6)
        period_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        ttk.Button(top, text="🔄 Refresh", command=self.refresh).pack(side="right")
        # Styles for alerts
        self.style = ttk.Style()
        self.style.configure("OK.TLabel", font=("Segoe UI", 10, "bold"))
        self.style.configure("ALERT.TLabel", font=("Segoe UI", 10, "bold"), foreground="#b00020")

        # Main grid
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # Row 1 cards
        row1 = ttk.Frame(wrap)
        row1.pack(fill="x", pady=(0, 10))

        self.card_today = self._make_card(row1, "Today", width=260)
        self.card_alerts = self._make_card(row1, "Alerts", width=260)
        self.card_finance = self._make_card(row1, "Finance (Selected Period)", width=320)

        self.card_today.pack(side="left", fill="y", padx=(0, 10))
        self.card_alerts.pack(side="left", fill="y", padx=(0, 10))
        self.card_finance.pack(side="left", fill="both", expand=True)
        # Row 1.5: Today's jobs
        today_box = ttk.LabelFrame(wrap, text="Today’s Jobs")
        today_box.pack(fill="both", expand=False, pady=(0, 10))

        self.today_tree = ttk.Treeview(
            today_box,
            columns=("date", "apartment", "cleaner", "status"),
            show="headings",
            height=6
        )
        for c, t, w in [
            ("date", "Date", 110),
            ("apartment", "Apartment", 280),
            ("cleaner", "Cleaner", 180),
            ("status", "Status", 120),
        ]:
            self.today_tree.heading(c, text=t)
            self.today_tree.column(c, width=w, anchor="w")
        self.today_tree.column("date", anchor="center")
        self.today_tree.column("status", anchor="center")

        self.today_tree.pack(fill="both", expand=True, padx=8, pady=8)
        self.today_tree.bind("<Double-1>", self._on_open_today_job)

        # Row 2: tables
        row2 = ttk.Frame(wrap)
        row2.pack(fill="both", expand=True)

        left = ttk.LabelFrame(row2, text="Upcoming Cleanings (Next 14 days)")
        right = ttk.LabelFrame(row2, text="Unpaid Invoices (Latest 12)")
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right.pack(side="left", fill="both", expand=True)

        self.upcoming_tree = ttk.Treeview(left, columns=("date", "apartment", "cleaner", "status"), show="headings", height=12)
        for c, t, w in [
            ("date", "Date", 110),
            ("apartment", "Apartment", 240),
            ("cleaner", "Cleaner", 160),
            ("status", "Status", 110),
        ]:
            self.upcoming_tree.heading(c, text=t)
            self.upcoming_tree.column(c, width=w, anchor="w")
        self.upcoming_tree.column("date", anchor="center")
        self.upcoming_tree.column("status", anchor="center")
        self.upcoming_tree.pack(fill="both", expand=True, padx=8, pady=8)

        self.unpaid_tree = ttk.Treeview(right, columns=("invoice_no", "date", "apartment", "total"), show="headings", height=12)
        for c, t, w in [
            ("invoice_no", "Invoice No", 110),
            ("date", "Date", 110),
            ("apartment", "Apartment", 240),
            ("total", "Total", 120),
        ]:
            self.unpaid_tree.heading(c, text=t)
            self.unpaid_tree.column(c, width=w, anchor="w")
        self.unpaid_tree.column("date", anchor="center")
        self.unpaid_tree.column("total", anchor="e")
        self.unpaid_tree.pack(fill="both", expand=True, padx=8, pady=8)
        # Double-click actions
        self.upcoming_tree.bind("<Double-1>", self._on_open_upcoming)
        self.unpaid_tree.bind("<Double-1>", self._on_open_unpaid)

        # Card content labels (filled in refresh())
        self.today_lines = self._card_lines(self.card_today)
        self.alert_lines = self._card_lines(self.card_alerts)
        # Quick actions under Alerts card
        alert_actions = ttk.Frame(self.card_alerts)
        alert_actions.pack(fill="x", padx=10, pady=(0, 8))

        ttk.Button(alert_actions, text="📌 View Unpaid Invoices →", command=self._jump_to_unpaid_invoices).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(alert_actions, text="🛠 View Open Issues →", command=self._jump_to_open_issues).pack(
            side="left"
        )
        self.finance_lines = self._card_lines(self.card_finance)

    def _make_card(self, parent, title: str, width: int = 260) -> ttk.LabelFrame:
        f = ttk.LabelFrame(parent, text=title)
        f.configure(width=width)
        f.pack_propagate(False)
        return f

    def _card_lines(self, card: ttk.LabelFrame):
        """
        Creates 5 lines of label/value inside a card.
        Returns dict {key: (label_widget, value_widget)} so we can update.
        """
        lines = {}
        inner = ttk.Frame(card)
        inner.pack(fill="both", expand=True, padx=10, pady=8)

        def add_line(key, label):
            row = ttk.Frame(inner)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=18).pack(side="left")
            val = ttk.Label(row, text="—", font=("Segoe UI", 10, "bold"))
            val.pack(side="right")
            lines[key] = val

        # These keys are generic; we reuse per card
        add_line("l1", "—")
        add_line("l2", "—")
        add_line("l3", "—")
        add_line("l4", "—")
        add_line("l5", "—")
        return lines

    def _set_card(self, lines, labels_and_values):
        """
        labels_and_values: list of (label_text, value_text)
        """
        keys = ["l1", "l2", "l3", "l4", "l5"]
        # Update left labels by changing the sibling label text (simpler: rebuild)
        # Instead of rebuilding, we’ll just set the value text and embed label in value.
        # We'll display: "Label: Value" as bold right side for clarity.
        for i, key in enumerate(keys):
            if i < len(labels_and_values):
                label, value = labels_and_values[i]
                lines[key].config(text=f"{label}: {value}")
            else:
                lines[key].config(text="")

    # ---------------- Data queries ----------------
    def refresh(self):
        today = str(date.today())
        period = self.period_var.get().strip() or "month"
        date_from, date_to = date_range_for(period)

        self._refresh_cards(today, date_from, date_to)
        self._refresh_today_jobs()
        self._refresh_upcoming()
        self._refresh_unpaid()

    def _refresh_today_jobs(self):
        for r in self.today_tree.get_children():
            self.today_tree.delete(r)

        today = str(date.today())

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT
                s.id,
                s.cleaning_date,
                COALESCE(a.name,''),
                COALESCE(c.name,'Not Assigned'),
                COALESCE(s.status,'scheduled')
            FROM cleaning_schedule s
            JOIN apartments a ON a.id = s.apartment_id
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            WHERE s.cleaning_date = ?
            ORDER BY a.name ASC
            LIMIT 200
        """, (today,))
        rows = cur.fetchall()
        conn.close()

        for schedule_id, d, apt, cleaner, status in rows:
            self.today_tree.insert("", "end", iid=str(schedule_id), values=(d, apt, cleaner, status))

    def _refresh_cards(self, today: str, date_from: str, date_to: str):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        # Today stats
        cur.execute("""
            SELECT
                SUM(CASE WHEN COALESCE(status,'scheduled') != 'completed' THEN 1 ELSE 0 END) AS scheduled,
                SUM(CASE WHEN COALESCE(status,'scheduled') = 'completed' THEN 1 ELSE 0 END) AS completed
            FROM cleaning_schedule
            WHERE cleaning_date = ?
        """, (today,))
        scheduled, completed = cur.fetchone() or (0, 0)

        # Alerts
        cur.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM invoices WHERE COALESCE(paid,0)=0")
        unpaid_count, unpaid_sum = cur.fetchone() or (0, 0)

        cur.execute("SELECT COUNT(*) FROM job_issues WHERE COALESCE(status,'open') != 'resolved'")
        open_issues = (cur.fetchone() or (0,))[0]

        # Turn Alerts card lines red if there are problems
        is_alert = (int(unpaid_count or 0) > 0) or (int(open_issues or 0) > 0)
        alert_style = "ALERT.TLabel" if is_alert else "OK.TLabel"

        for k in ["l1", "l2", "l3", "l4", "l5"]:
            try:
                self.alert_lines[k].config(style=alert_style)
            except Exception:
                pass

        # Finance for selected period (simple invoice/expense totals)
        cur.execute("""
            SELECT COALESCE(SUM(total),0), COALESCE(SUM(net_amount),0), COALESCE(SUM(vat),0)
            FROM invoices
            WHERE cleaning_date BETWEEN ? AND ?
        """, (date_from, date_to))
        inv_total, inv_net, inv_vat = cur.fetchone() or (0, 0, 0)

        cur.execute("""
            SELECT COALESCE(SUM(total),0), COALESCE(SUM(net_amount),0), COALESCE(SUM(vat),0)
            FROM expenses
            WHERE expense_date BETWEEN ? AND ?
        """, (date_from, date_to))
        exp_total, exp_net, exp_vat = cur.fetchone() or (0, 0, 0)

        net_cash = float(inv_total or 0) - float(exp_total or 0)

        # Quality for selected period
        cur.execute("""
            SELECT
                AVG(CASE WHEN r.rating > 0 THEN r.rating END) AS avg_rating,
                SUM(CASE WHEN r.rating > 0 AND r.rating <= 3 THEN 1 ELSE 0 END) AS low_ratings
            FROM cleaning_schedule s
            LEFT JOIN job_reviews r ON r.schedule_id = s.id
            WHERE s.cleaning_date BETWEEN ? AND ?
              AND COALESCE(s.status,'scheduled') = 'completed'
        """, (date_from, date_to))
        avg_rating, low_ratings = cur.fetchone() or (None, 0)
        conn.close()

        # Fill cards
        self._set_card(self.today_lines, [
            ("Date", today),
            ("Scheduled", str(int(scheduled or 0))),
            ("Completed", str(int(completed or 0))),
        ])

        self._set_card(self.alert_lines, [
            ("Unpaid invoices", str(int(unpaid_count or 0))),
            ("Unpaid total", _fmt_nok(unpaid_sum)),
            ("Open issues", str(int(open_issues or 0))),
        ])

        self._set_card(self.finance_lines, [
            (f"Revenue ({self.period_var.get()})", _fmt_nok(inv_total)),
            ("Expenses", _fmt_nok(exp_total)),
            ("Net", _fmt_nok(net_cash)),
            ("VAT out (inv)", _fmt_nok(inv_vat)),
            ("Avg rating", f"{float(avg_rating or 0):.2f}" if avg_rating else "—"),
        ])

    def _refresh_upcoming(self):
        for r in self.upcoming_tree.get_children():
            self.upcoming_tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

    # Next 14 days (including today)
        cur.execute("""
            SELECT
                s.id,
                s.cleaning_date,
                COALESCE(a.name,''),
                COALESCE(c.name,'Not Assigned'),
                COALESCE(s.status,'scheduled')
            FROM cleaning_schedule s
            JOIN apartments a ON a.id = s.apartment_id
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            WHERE date(s.cleaning_date) >= date('now')
            AND date(s.cleaning_date) <= date('now', '+14 day')
            ORDER BY s.cleaning_date ASC, a.name ASC
            LIMIT 200
        """)
        rows = cur.fetchall()
        conn.close()

        for schedule_id, d, apt, cleaner, status in rows:
            # Use schedule_id as iid (hidden id)
            self.upcoming_tree.insert("", "end", iid=str(schedule_id), values=(d, apt, cleaner, status))

    def _refresh_unpaid(self):
        for r in self.unpaid_tree.get_children():
            self.unpaid_tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT
                i.id,
                COALESCE(i.invoice_no, ''),
                COALESCE(i.invoice_date, i.cleaning_date, ''),
                COALESCE(a.name,''),
                COALESCE(i.total,0)
            FROM invoices i
            JOIN apartments a ON a.id = i.apartment_id
            WHERE COALESCE(i.paid,0) = 0
            ORDER BY COALESCE(i.invoice_date, i.cleaning_date) DESC, i.id DESC
            LIMIT 12
        """)
        rows = cur.fetchall()
        conn.close()

        for invoice_id, inv_no, d, apt, total in rows:
            inv_no = inv_no or "—"
            self.unpaid_tree.insert("", "end", iid=str(invoice_id), values=(inv_no, d, apt, f"{float(total or 0):.2f}"))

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


    def _on_open_unpaid(self, _event=None):
        """
        Double-click unpaid invoice -> jump to InvoiceTab and select invoice by id
        """
        sel = self.unpaid_tree.selection()
        if not sel:
            return
        try:
            invoice_id = int(sel[0])  # iid is invoice_id
        except Exception:
            return

        tabs, invoice_tab = self._find_tab_by_classname("InvoiceTab")
        if not tabs or not invoice_tab:
            return

        tabs.select(invoice_tab)

        # Call helper if it exists (we’ll add it in InvoiceTab in step B)
        if hasattr(invoice_tab, "select_invoice_by_id"):
            invoice_tab.select_invoice_by_id(invoice_id)


    def _on_open_upcoming(self, _event=None):
        """
        Double-click upcoming cleaning -> jump to CalendarView and open that date/day view
        """
        sel = self.upcoming_tree.selection()
        if not sel:
            return

        # Get date from displayed values
        vals = self.upcoming_tree.item(sel[0]).get("values", [])
        if not vals:
            return
        day_str = vals[0]  # first column is date

        tabs, cal_tab = self._find_tab_by_classname("CalendarView")
        if not tabs or not cal_tab:
            return

        tabs.select(cal_tab)

        # CalendarView already has show_day(day_str) in your codebase
        if hasattr(cal_tab, "show_day"):
            cal_tab.show_day(day_str)
    
    def _jump_to_unpaid_invoices(self):
        tabs, invoice_tab = self._find_tab_by_classname("InvoiceTab")
        if not tabs or not invoice_tab:
            return

        tabs.select(invoice_tab)

    # Best effort: set filters to show unpaid
        if hasattr(invoice_tab, "paid_var"):
            try:
                invoice_tab.paid_var.set("Unpaid")
            except Exception:
                pass

    # Clear other filters if possible (optional)
        if hasattr(invoice_tab, "search_var"):
            try:
                invoice_tab.search_var.set("")
            except Exception:
                pass

        if hasattr(invoice_tab, "apply_filters"):
            invoice_tab.apply_filters()
        else:
            # fallback
            if hasattr(invoice_tab, "load_invoices"):
                invoice_tab.load_invoices()


    def _jump_to_open_issues(self):
        tabs, issues_tab = self._find_tab_by_classname("IssuesTab")
        if not tabs or not issues_tab:
            return

        tabs.select(issues_tab)

    # Set a sensible date window and status
        try:
            issues_tab.from_entry.delete(0, tk.END)
            issues_tab.from_entry.insert(0, f"{date.today().year}-01-01")
            issues_tab.to_entry.delete(0, tk.END)
            issues_tab.to_entry.insert(0, str(date.today()))
        except Exception:
            pass

        # "All" but open/in_progress are what we care about; simplest is show "All"
        # If you want only open: set to "open"
        try:
            issues_tab.status_var.set("All")
        except Exception:
            pass

        if hasattr(issues_tab, "load_issues"):
            issues_tab.load_issues()


    def _on_open_today_job(self, _event=None):
        sel = self.today_tree.selection()
        if not sel:
            return
        vals = self.today_tree.item(sel[0]).get("values", [])
        if not vals:
            return
        day_str = vals[0]

        tabs, cal_tab = self._find_tab_by_classname("CalendarView")
        if not tabs or not cal_tab:
            return

        tabs.select(cal_tab)
        if hasattr(cal_tab, "show_day"):
            cal_tab.show_day(day_str)

        