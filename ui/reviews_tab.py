# ui/reviews_tab.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from datetime import date

from data.database import DB_PATH, save_job_review, get_cleaner_review_stats
from data.database import date_range_for, mark_schedule_completed


class ReviewsTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()
        self.load_jobs()

    def create_widgets(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Button(top, text="🔄 Refresh", command=self.load_jobs).pack(side="left")
        ttk.Button(top, text="✅ Mark Completed", command=self.mark_completed).pack(side="left", padx=6)
        ttk.Button(top, text="⭐ Add / Edit Review", command=self.open_review_form).pack(side="left", padx=6)

        # Stats range
        ttk.Label(top, text="Stats:").pack(side="left", padx=(20, 4))
        self.period_var = tk.StringVar(value="month")
        self.period_cb = ttk.Combobox(top, state="readonly", width=10, textvariable=self.period_var,
                                      values=["week", "month", "year"])
        self.period_cb.pack(side="left")
        ttk.Button(top, text="📊 Show Cleaner Stats", command=self.show_stats).pack(side="left", padx=6)

        # Jobs table
        cols = ("id", "date", "apartment", "cleaner", "status", "rating")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.pack(fill="both", expand=True, padx=10, pady=8)

        headers = {
            "id": "Schedule ID",
            "date": "Date",
            "apartment": "Apartment",
            "cleaner": "Cleaner",
            "status": "Status",
            "rating": "Rating",
        }
        for c in cols:
            self.tree.heading(c, text=headers.get(c, c))
            self.tree.column(c, width=120)

        self.tree.column("apartment", width=220)
        self.tree.column("cleaner", width=180)
        self.tree.column("status", width=120, anchor="center")
        self.tree.column("rating", width=80, anchor="center")
        self.tree.column("id", width=90, anchor="center")
        self.tree.column("date", width=120, anchor="center")

    def load_jobs(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT
                s.id,
                s.cleaning_date,
                a.name,
                COALESCE(c.name,'Not Assigned') AS cleaner,
                COALESCE(s.status,'scheduled') AS status,
                COALESCE(r.rating, 0) AS rating
            FROM cleaning_schedule s
            JOIN apartments a ON a.id = s.apartment_id
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            LEFT JOIN job_reviews r ON r.schedule_id = s.id
            ORDER BY s.cleaning_date DESC, s.id DESC
            LIMIT 400
        """)
        rows = cur.fetchall()
        conn.close()

        for sid, d, apt, cleaner, status, rating in rows:
            rating_txt = "" if int(rating or 0) == 0 else str(int(rating))
            self.tree.insert("", "end", values=(sid, d, apt, cleaner, status, rating_txt))

    def _selected_schedule_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return int(self.tree.item(sel[0])["values"][0])

    def mark_completed(self):
        sid = self._selected_schedule_id()
        if not sid:
            messagebox.showerror("Error", "Select a job first.")
            return

        if not messagebox.askyesno("Confirm", f"Mark Schedule #{sid} as COMPLETED?"):
            return

        mark_schedule_completed(sid)
        self.load_jobs()

    def open_review_form(self):
        sid = self._selected_schedule_id()
        if not sid:
            messagebox.showerror("Error", "Select a job first.")
            return

        win = tk.Toplevel(self)
        win.title(f"Review - Schedule #{sid}")
        win.geometry("420x360")
        win.resizable(False, False)

        ttk.Label(win, text="Rating (1-5)").pack(pady=(12, 2))
        rating_var = tk.StringVar(value="5")
        rating_cb = ttk.Combobox(win, state="readonly", values=["1", "2", "3", "4", "5"], textvariable=rating_var)
        rating_cb.pack(fill="x", padx=12)

        ttk.Label(win, text="Tip (optional) NOK").pack(pady=(10, 2))
        tip_entry = ttk.Entry(win)
        tip_entry.pack(fill="x", padx=12)
        tip_entry.insert(0, "0")

        ttk.Label(win, text="Comment").pack(pady=(10, 2))
        comment_txt = tk.Text(win, height=7, wrap="word")
        comment_txt.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        def save():
            try:
                rating = int(rating_var.get())
            except ValueError:
                messagebox.showerror("Error", "Rating must be 1..5")
                return

            try:
                tip = float(tip_entry.get().strip() or 0)
            except ValueError:
                messagebox.showerror("Error", "Tip must be a number")
                return

            comment = comment_txt.get("1.0", tk.END).strip()
            save_job_review(sid, rating, comment, tip_amount=tip)
            self.load_jobs()
            win.destroy()
            messagebox.showinfo("Saved", "Review saved ✅")

        ttk.Button(win, text="💾 Save Review", command=save).pack(pady=10)

    def show_stats(self):
        period = self.period_var.get().strip() or "month"
        start, end = date_range_for(period)

        rows = get_cleaner_review_stats(start, end)

        win = tk.Toplevel(self)
        win.title(f"Cleaner Stats ({period})")
        win.geometry("650x340")

        cols = ("cleaner", "jobs", "avg_rating", "low_ratings")
        t = ttk.Treeview(win, columns=cols, show="headings", height=12)
        t.pack(fill="both", expand=True, padx=10, pady=10)

        t.heading("cleaner", text="Cleaner")
        t.heading("jobs", text="Completed Jobs")
        t.heading("avg_rating", text="Avg Rating")
        t.heading("low_ratings", text="<= 3 Stars")

        t.column("cleaner", width=260)
        t.column("jobs", width=120, anchor="center")
        t.column("avg_rating", width=120, anchor="center")
        t.column("low_ratings", width=120, anchor="center")

        for cleaner_name, jobs, avg_rating, low_count in rows:
            t.insert("", "end", values=(
                cleaner_name,
                int(jobs or 0),
                f"{float(avg_rating or 0):.2f}" if avg_rating else "",
                int(low_count or 0)
            ))
