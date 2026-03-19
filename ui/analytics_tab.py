# ui/analytics_tab.py
import tkinter as tk
from tkinter import ttk
import sqlite3
from datetime import date

from data.database import DB_PATH


def _fmt_nok(x) -> str:
    try:
        return f"{float(x or 0):,.2f} NOK".replace(",", " ")
    except Exception:
        return "0.00 NOK"


class AnalyticsTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.months_var = tk.StringVar(value="6")
        self._build_ui()
        self.refresh()

    # ---------------- UI ----------------
    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Analytics", font=("Segoe UI", 14, "bold")).pack(side="left")

        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=12)

        ttk.Label(top, text="Months:").pack(side="left")
        cb = ttk.Combobox(top, state="readonly", width=6, textvariable=self.months_var, values=["3", "6", "12"])
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        ttk.Button(top, text="🔄 Refresh", command=self.refresh).pack(side="right")

        # KPI row
        kpi_row = ttk.Frame(self)
        kpi_row.pack(fill="x", padx=10, pady=(0, 10))

        self.kpi_rev = self._make_kpi(kpi_row, "Revenue")
        self.kpi_exp = self._make_kpi(kpi_row, "Expenses")
        self.kpi_profit = self._make_kpi(kpi_row, "Profit")
        self.kpi_unpaid = self._make_kpi(kpi_row, "Unpaid Invoices")

        self.kpi_rev.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_exp.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_profit.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_unpaid.pack(side="left", fill="x", expand=True)

        # Charts row
        charts = ttk.Frame(self)
        charts.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        revenue_box = ttk.LabelFrame(charts, text="Revenue vs Expenses")
        jobs_box = ttk.LabelFrame(charts, text="Completed Jobs")
        revenue_box.pack(side="left", fill="both", expand=True, padx=(0, 8))
        jobs_box.pack(side="left", fill="both", expand=True)

        self.rev_canvas = tk.Canvas(revenue_box, height=280, bg="white", highlightthickness=1, highlightbackground="#ddd")
        self.rev_canvas.pack(fill="both", expand=True, padx=8, pady=8)

        self.jobs_canvas = tk.Canvas(jobs_box, height=280, bg="white", highlightthickness=1, highlightbackground="#ddd")
        self.jobs_canvas.pack(fill="both", expand=True, padx=8, pady=8)

        # Bottom row
        bottom = ttk.Frame(self)
        bottom.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        cleaner_box = ttk.LabelFrame(bottom, text="Top Cleaners")
        cleaner_box.pack(fill="both", expand=True)

        self.cleaner_tree = ttk.Treeview(
            cleaner_box,
            columns=("name", "jobs", "avg_rating", "low_ratings"),
            show="headings",
            height=10
        )
        self.cleaner_tree.pack(fill="both", expand=True, padx=8, pady=8)

        self.cleaner_tree.heading("name", text="Cleaner")
        self.cleaner_tree.heading("jobs", text="Jobs")
        self.cleaner_tree.heading("avg_rating", text="Avg Rating")
        self.cleaner_tree.heading("low_ratings", text="Low Ratings")

        self.cleaner_tree.column("name", width=220, anchor="w")
        self.cleaner_tree.column("jobs", width=90, anchor="center")
        self.cleaner_tree.column("avg_rating", width=110, anchor="center")
        self.cleaner_tree.column("low_ratings", width=110, anchor="center")

    def _make_kpi(self, parent, title: str):
        box = ttk.LabelFrame(parent, text=title)
        val = ttk.Label(box, text="—", font=("Segoe UI", 14, "bold"))
        val.pack(anchor="w", padx=10, pady=(10, 4))
        sub = ttk.Label(box, text="", foreground="#555")
        sub.pack(anchor="w", padx=10, pady=(0, 10))
        box.value_label = val
        box.sub_label = sub
        return box

    # ---------------- Data ----------------
    def refresh(self):
        months = int(self.months_var.get() or "6")
        data = self._get_monthly_data(months)
        self._update_kpis(data)
        self._draw_revenue_chart(data)
        self._draw_jobs_chart(data)
        self._load_cleaners(months)

    def _get_monthly_data(self, months: int):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute(f"""
            WITH RECURSIVE m(n, ym) AS (
                SELECT 0, strftime('%Y-%m', 'now', 'start of month')
                UNION ALL
                SELECT n+1, strftime('%Y-%m', 'now', 'start of month', '-' || (n+1) || ' months')
                FROM m
                WHERE n+1 < ?
            )
            SELECT ym
            FROM m
            ORDER BY ym
        """, (months,))
        month_list = [r[0] for r in cur.fetchall()]

        rows = []
        for ym in month_list:
            cur.execute("""
                SELECT COALESCE(SUM(total),0)
                FROM invoices
                WHERE strftime('%Y-%m', COALESCE(invoice_date, cleaning_date)) = ?
            """, (ym,))
            revenue = float(cur.fetchone()[0] or 0)

            cur.execute("""
                SELECT COALESCE(SUM(total),0)
                FROM expenses
                WHERE strftime('%Y-%m', expense_date) = ?
            """, (ym,))
            expenses = float(cur.fetchone()[0] or 0)

            cur.execute("""
                SELECT COUNT(*)
                FROM cleaning_schedule
                WHERE strftime('%Y-%m', cleaning_date) = ?
                  AND COALESCE(status,'scheduled') = 'completed'
            """, (ym,))
            jobs = int(cur.fetchone()[0] or 0)

            rows.append({
                "month": ym,
                "revenue": revenue,
                "expenses": expenses,
                "profit": revenue - expenses,
                "jobs": jobs,
            })

        cur.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM invoices WHERE COALESCE(paid,0)=0")
        unpaid_count, unpaid_total = cur.fetchone() or (0, 0)

        conn.close()
        return {
            "months": rows,
            "unpaid_count": int(unpaid_count or 0),
            "unpaid_total": float(unpaid_total or 0),
        }

    def _load_cleaners(self, months: int):
        for r in self.cleaner_tree.get_children():
            self.cleaner_tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute(f"""
            SELECT
                COALESCE(c.name, '(Unassigned)') AS cleaner_name,
                COUNT(DISTINCT s.id) AS jobs_completed,
                AVG(CASE WHEN r.rating > 0 THEN r.rating END) AS avg_rating,
                SUM(CASE WHEN r.rating > 0 AND r.rating <= 3 THEN 1 ELSE 0 END) AS low_ratings
            FROM cleaning_schedule s
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            LEFT JOIN job_reviews r ON r.schedule_id = s.id
            WHERE date(s.cleaning_date) >= date('now', 'start of month', '-' || (? - 1) || ' months')
              AND COALESCE(s.status,'scheduled') = 'completed'
            GROUP BY cleaner_name
            ORDER BY jobs_completed DESC, avg_rating DESC
            LIMIT 12
        """, (months,))
        rows = cur.fetchall()
        conn.close()

        for name, jobs, avg_rating, low_ratings in rows:
            self.cleaner_tree.insert("", "end", values=(
                name,
                int(jobs or 0),
                f"{float(avg_rating):.2f}" if avg_rating is not None else "—",
                int(low_ratings or 0),
            ))

    # ---------------- KPI / Charts ----------------
    def _update_kpis(self, data):
        months = data["months"]
        total_revenue = sum(x["revenue"] for x in months)
        total_expenses = sum(x["expenses"] for x in months)
        total_profit = total_revenue - total_expenses

        self.kpi_rev.value_label.config(text=_fmt_nok(total_revenue))
        self.kpi_rev.sub_label.config(text=f"Last {len(months)} month(s)")

        self.kpi_exp.value_label.config(text=_fmt_nok(total_expenses))
        self.kpi_exp.sub_label.config(text=f"Last {len(months)} month(s)")

        self.kpi_profit.value_label.config(text=_fmt_nok(total_profit))
        self.kpi_profit.sub_label.config(text=f"Net result")

        self.kpi_unpaid.value_label.config(text=str(data['unpaid_count']))
        self.kpi_unpaid.sub_label.config(text=f"{_fmt_nok(data['unpaid_total'])}")

    def _draw_revenue_chart(self, data):
        self.rev_canvas.delete("all")
        rows = data["months"]
        if not rows:
            self.rev_canvas.create_text(200, 140, text="No data")
            return

        w = max(self.rev_canvas.winfo_width(), 420)
        h = max(self.rev_canvas.winfo_height(), 280)
        left, top, right, bottom = 45, 20, w - 20, h - 35

        self.rev_canvas.create_line(left, bottom, right, bottom)
        self.rev_canvas.create_line(left, top, left, bottom)

        max_val = max(max(r["revenue"], r["expenses"]) for r in rows) or 1
        count = len(rows)
        group_w = (right - left) / max(count, 1)
        bar_w = max(12, min(28, int(group_w * 0.28)))

        for i, r in enumerate(rows):
            cx = left + i * group_w + group_w / 2

            rev_h = ((bottom - top) * (r["revenue"] / max_val)) if max_val else 0
            exp_h = ((bottom - top) * (r["expenses"] / max_val)) if max_val else 0

            # Revenue bar
            self.rev_canvas.create_rectangle(
                cx - bar_w - 2, bottom - rev_h, cx - 2, bottom,
                fill="#4caf50", outline=""
            )
            # Expense bar
            self.rev_canvas.create_rectangle(
                cx + 2, bottom - exp_h, cx + bar_w + 2, bottom,
                fill="#f44336", outline=""
            )

            self.rev_canvas.create_text(cx, bottom + 12, text=r["month"][5:], font=("Segoe UI", 8))

        self.rev_canvas.create_text(right - 90, top + 10, text="Green = Revenue", fill="#4caf50", anchor="w")
        self.rev_canvas.create_text(right - 90, top + 26, text="Red = Expenses", fill="#f44336", anchor="w")

    def _draw_jobs_chart(self, data):
        self.jobs_canvas.delete("all")
        rows = data["months"]
        if not rows:
            self.jobs_canvas.create_text(200, 140, text="No data")
            return

        w = max(self.jobs_canvas.winfo_width(), 420)
        h = max(self.jobs_canvas.winfo_height(), 280)
        left, top, right, bottom = 45, 20, w - 20, h - 35

        self.jobs_canvas.create_line(left, bottom, right, bottom)
        self.jobs_canvas.create_line(left, top, left, bottom)

        max_val = max((r["jobs"] for r in rows), default=1) or 1
        count = len(rows)
        group_w = (right - left) / max(count, 1)
        bar_w = max(18, min(34, int(group_w * 0.45)))

        for i, r in enumerate(rows):
            cx = left + i * group_w + group_w / 2
            bar_h = ((bottom - top) * (r["jobs"] / max_val)) if max_val else 0

            self.jobs_canvas.create_rectangle(
                cx - bar_w / 2, bottom - bar_h, cx + bar_w / 2, bottom,
                fill="#2196f3", outline=""
            )
            self.jobs_canvas.create_text(cx, bottom - bar_h - 10, text=str(r["jobs"]), font=("Segoe UI", 8))
            self.jobs_canvas.create_text(cx, bottom + 12, text=r["month"][5:], font=("Segoe UI", 8))