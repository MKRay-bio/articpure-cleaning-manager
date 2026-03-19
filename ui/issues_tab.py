# ui/issues_tab.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from datetime import date

from data.database import DB_PATH
from data.database import create_issue, update_issue, delete_issue


ISSUE_TYPES = ["Missed Spot", "Quality Concern", "Damage", "Access Issue", "Late / No-show", "Other"]
STATUSES = ["open", "in_progress", "resolved"]


class IssuesTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()
        self.load_issues()

    def create_widgets(self):
        # ---------- Top filters ----------
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Label(top, text="From").pack(side="left")
        self.from_entry = ttk.Entry(top, width=12)
        self.from_entry.pack(side="left", padx=6)
        self.from_entry.insert(0, f"{date.today().year}-01-01")

        ttk.Label(top, text="To").pack(side="left")
        self.to_entry = ttk.Entry(top, width=12)
        self.to_entry.pack(side="left", padx=6)
        self.to_entry.insert(0, str(date.today()))

        ttk.Label(top, text="Status").pack(side="left", padx=(12, 0))
        self.status_var = tk.StringVar(value="All")
        self.status_cb = ttk.Combobox(top, state="readonly", width=14, textvariable=self.status_var)
        self.status_cb["values"] = ["All"] + STATUSES
        self.status_cb.pack(side="left", padx=6)

        ttk.Button(top, text="🔄 Refresh", command=self.load_issues).pack(side="right")

        # ---------- Buttons ----------
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=10, pady=(0, 8))

        ttk.Button(btns, text="➕ Add Issue", command=self.add_issue).pack(side="left", padx=5)
        ttk.Button(btns, text="✏️ Edit", command=self.edit_issue).pack(side="left", padx=5)
        ttk.Button(btns, text="🗑 Delete", command=self.delete_issue).pack(side="left", padx=5)

        # ---------- Table ----------
        cols = ("id", "schedule_id", "date", "apartment", "cleaner", "type", "status", "created_at", "resolved_at")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.pack(expand=True, fill="both", padx=10, pady=8)

        headers = {
            "id": "Issue ID",
            "schedule_id": "Schedule ID",
            "date": "Cleaning Date",
            "apartment": "Apartment",
            "cleaner": "Cleaner",
            "type": "Issue Type",
            "status": "Status",
            "created_at": "Created",
            "resolved_at": "Resolved",
        }

        for c in cols:
            self.tree.heading(c, text=headers.get(c, c.title()))
            self.tree.column(c, width=120)

        self.tree.column("id", width=80, anchor="center")
        self.tree.column("schedule_id", width=90, anchor="center")
        self.tree.column("status", width=110, anchor="center")
        self.tree.column("date", width=110, anchor="center")
        self.tree.column("created_at", width=160, anchor="center")
        self.tree.column("resolved_at", width=160, anchor="center")
        self.tree.column("apartment", width=220, anchor="w")
        self.tree.column("cleaner", width=180, anchor="w")
        self.tree.column("type", width=160, anchor="w")

        self.tree.bind("<Double-1>", lambda _e: self.edit_issue())

    # ---------- Data ----------
    def _selected_issue_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return int(self.tree.item(sel[0])["values"][0])

    def load_issues(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        date_from = self.from_entry.get().strip()
        date_to = self.to_entry.get().strip()
        status = self.status_var.get().strip()

        where = ["date(ji.created_at) BETWEEN ? AND ?"]
        params = [date_from, date_to]

        if status != "All":
            where.append("ji.status = ?")
            params.append(status)

        sql = f"""
            SELECT
                ji.id,
                ji.schedule_id,
                COALESCE(s.cleaning_date,''),
                COALESCE(a.name,''),
                COALESCE(c.name,''),
                COALESCE(ji.issue_type,''),
                COALESCE(ji.status,'open'),
                COALESCE(ji.created_at,''),
                COALESCE(ji.resolved_at,'')
            FROM job_issues ji
            LEFT JOIN cleaning_schedule s ON s.id = ji.schedule_id
            LEFT JOIN apartments a ON a.id = s.apartment_id
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            WHERE {" AND ".join(where)}
            ORDER BY ji.created_at DESC, ji.id DESC
        """

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall()
        conn.close()

        for row in rows:
            self.tree.insert("", "end", values=row)

    # ---------- Forms ----------
    def add_issue(self):
        self._open_issue_form()

    def edit_issue(self):
        issue_id = self._selected_issue_id()
        if not issue_id:
            messagebox.showerror("Error", "Select an issue first.")
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT id, schedule_id, COALESCE(issue_type,''), COALESCE(description,''),
                   COALESCE(status,'open'), COALESCE(resolution,'')
            FROM job_issues
            WHERE id=?
        """, (issue_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            messagebox.showerror("Error", "Issue not found.")
            return

        self._open_issue_form(existing=row)

    def delete_issue(self):
        issue_id = self._selected_issue_id()
        if not issue_id:
            messagebox.showerror("Error", "Select an issue first.")
            return

        if not messagebox.askyesno("Confirm", f"Delete issue #{issue_id}?"):
            return

        delete_issue(issue_id)
        self.load_issues()
        messagebox.showinfo("Deleted", "Issue deleted successfully.")

    # ui/issues_tab.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from datetime import date

from data.database import DB_PATH
from data.database import create_issue, update_issue, delete_issue


ISSUE_TYPES = ["Missed Spot", "Quality Concern", "Damage", "Access Issue", "Late / No-show", "Other"]
STATUSES = ["open", "in_progress", "resolved"]


class IssuesTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()
        self.load_issues()

    def create_widgets(self):
        # ---------- Top filters ----------
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Label(top, text="From").pack(side="left")
        self.from_entry = ttk.Entry(top, width=12)
        self.from_entry.pack(side="left", padx=6)
        self.from_entry.insert(0, f"{date.today().year}-01-01")

        ttk.Label(top, text="To").pack(side="left")
        self.to_entry = ttk.Entry(top, width=12)
        self.to_entry.pack(side="left", padx=6)
        self.to_entry.insert(0, str(date.today()))

        ttk.Label(top, text="Status").pack(side="left", padx=(12, 0))
        self.status_var = tk.StringVar(value="All")
        self.status_cb = ttk.Combobox(top, state="readonly", width=14, textvariable=self.status_var)
        self.status_cb["values"] = ["All"] + STATUSES
        self.status_cb.pack(side="left", padx=6)

        ttk.Button(top, text="🔄 Refresh", command=self.load_issues).pack(side="right")

        # ---------- Buttons ----------
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=10, pady=(0, 8))

        ttk.Button(btns, text="➕ Add Issue", command=self.add_issue).pack(side="left", padx=5)
        ttk.Button(btns, text="✏️ Edit", command=self.edit_issue).pack(side="left", padx=5)
        ttk.Button(btns, text="🗑 Delete", command=self.delete_issue).pack(side="left", padx=5)

        # ---------- Table ----------
        cols = ("id", "schedule_id", "date", "apartment", "cleaner", "type", "status", "created_at", "resolved_at")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.pack(expand=True, fill="both", padx=10, pady=8)

        headers = {
            "id": "Issue ID",
            "schedule_id": "Schedule ID",
            "date": "Cleaning Date",
            "apartment": "Apartment",
            "cleaner": "Cleaner",
            "type": "Issue Type",
            "status": "Status",
            "created_at": "Created",
            "resolved_at": "Resolved",
        }

        for c in cols:
            self.tree.heading(c, text=headers.get(c, c.title()))
            self.tree.column(c, width=120)

        self.tree.column("id", width=80, anchor="center")
        self.tree.column("schedule_id", width=90, anchor="center")
        self.tree.column("status", width=110, anchor="center")
        self.tree.column("date", width=110, anchor="center")
        self.tree.column("created_at", width=160, anchor="center")
        self.tree.column("resolved_at", width=160, anchor="center")
        self.tree.column("apartment", width=220, anchor="w")
        self.tree.column("cleaner", width=180, anchor="w")
        self.tree.column("type", width=160, anchor="w")

        self.tree.bind("<Double-1>", lambda _e: self.edit_issue())

    # ---------- Data ----------
    def _selected_issue_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return int(self.tree.item(sel[0])["values"][0])

    def load_issues(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        date_from = self.from_entry.get().strip()
        date_to = self.to_entry.get().strip()
        status = self.status_var.get().strip()

        where = ["date(ji.created_at) BETWEEN ? AND ?"]
        params = [date_from, date_to]

        if status != "All":
            where.append("ji.status = ?")
            params.append(status)

        sql = f"""
            SELECT
                ji.id,
                ji.schedule_id,
                COALESCE(s.cleaning_date,''),
                COALESCE(a.name,''),
                COALESCE(c.name,''),
                COALESCE(ji.issue_type,''),
                COALESCE(ji.status,'open'),
                COALESCE(ji.created_at,''),
                COALESCE(ji.resolved_at,'')
            FROM job_issues ji
            LEFT JOIN cleaning_schedule s ON s.id = ji.schedule_id
            LEFT JOIN apartments a ON a.id = s.apartment_id
            LEFT JOIN cleaners c ON c.id = s.cleaner_id
            WHERE {" AND ".join(where)}
            ORDER BY ji.created_at DESC, ji.id DESC
        """

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall()
        conn.close()

        for row in rows:
            self.tree.insert("", "end", values=row)

    # ---------- Forms ----------
    def add_issue(self):
        self._open_issue_form()

    def edit_issue(self):
        issue_id = self._selected_issue_id()
        if not issue_id:
            messagebox.showerror("Error", "Select an issue first.")
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT id, schedule_id, COALESCE(issue_type,''), COALESCE(description,''),
                   COALESCE(status,'open'), COALESCE(resolution,'')
            FROM job_issues
            WHERE id=?
        """, (issue_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            messagebox.showerror("Error", "Issue not found.")
            return

        self._open_issue_form(existing=row)

    def delete_issue(self):
        issue_id = self._selected_issue_id()
        if not issue_id:
            messagebox.showerror("Error", "Select an issue first.")
            return

        if not messagebox.askyesno("Confirm", f"Delete issue #{issue_id}?"):
            return

        delete_issue(issue_id)
        self.load_issues()
        messagebox.showinfo("Deleted", "Issue deleted successfully.")

    def _open_issue_form(self, existing=None):
        """
        existing = (id, schedule_id, issue_type, description, status, resolution)
        """
        win = tk.Toplevel(self)
        win.title("Issue" if not existing else f"Edit Issue #{existing[0]}")
        win.geometry("460x520")
        win.resizable(False, False)

        # Schedule id
        ttk.Label(win, text="Schedule ID (required)").pack(pady=(12, 2))
        schedule_entry = ttk.Entry(win)
        schedule_entry.pack(fill="x", padx=12)

        # Issue type
        ttk.Label(win, text="Issue Type").pack(pady=(10, 2))
        issue_type_var = tk.StringVar()
        issue_type_cb = ttk.Combobox(win, state="readonly", values=ISSUE_TYPES, textvariable=issue_type_var)
        issue_type_cb.pack(fill="x", padx=12)

        # Status
        ttk.Label(win, text="Status").pack(pady=(10, 2))
        status_var = tk.StringVar(value="open")
        status_cb = ttk.Combobox(win, state="readonly", values=STATUSES, textvariable=status_var)
        status_cb.pack(fill="x", padx=12)

        # Description
        ttk.Label(win, text="Description").pack(pady=(10, 2))
        desc_txt = tk.Text(win, height=7, wrap="word")
        desc_txt.pack(fill="both", expand=False, padx=12)

        # Resolution
        ttk.Label(win, text="Resolution / Notes").pack(pady=(10, 2))
        res_txt = tk.Text(win, height=7, wrap="word")
        res_txt.pack(fill="both", expand=False, padx=12)

        # Prefill
        if existing:
            _id, schedule_id, issue_type, desc, status, resolution = existing
            schedule_entry.insert(0, str(schedule_id))
            issue_type_var.set(issue_type or "Other")
            status_var.set(status or "open")
            desc_txt.insert("1.0", desc or "")
            res_txt.insert("1.0", resolution or "")
        else:
            issue_type_var.set("Missed Spot")
            status_var.set("open")

        def save():
            # validate schedule_id exists
            try:
                schedule_id = int(schedule_entry.get().strip())
            except ValueError:
                messagebox.showerror("Error", "Schedule ID must be a number.")
                return

            issue_type = issue_type_var.get().strip() or "Other"
            status = status_var.get().strip() or "open"
            desc = desc_txt.get("1.0", tk.END).strip()
            resolution = res_txt.get("1.0", tk.END).strip()

            if not desc:
                messagebox.showerror("Error", "Description is required.")
                return

            # verify schedule exists (avoid orphan issues)
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT id FROM cleaning_schedule WHERE id=?", (schedule_id,))
            ok = cur.fetchone() is not None
            conn.close()
            if not ok:
                messagebox.showerror("Error", f"Schedule #{schedule_id} not found.")
                return

            if existing:
                issue_id = int(existing[0])
                update_issue(issue_id, issue_type, desc, status, resolution)
            else:
                create_issue(schedule_id, issue_type, desc, status)

            self.load_issues()
            win.destroy()
            messagebox.showinfo("Saved", "Issue saved successfully ✅")
    
    

        ttk.Button(win, text="💾 Save", command=save).pack(pady=14)
