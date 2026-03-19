# ui/cleaners_tab.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3

from data.database import DB_PATH


class CleanersTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()
        self.load_cleaners()

    def create_widgets(self):
        # Top buttons
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=8, pady=8)

        ttk.Button(btns, text="➕ Add Cleaner", command=self.add_cleaner).pack(side="left", padx=5)
        ttk.Button(btns, text="✏️ Edit Cleaner", command=self.edit_cleaner).pack(side="left", padx=5)
        ttk.Button(btns, text="🗑 Delete Cleaner", command=self.delete_cleaner).pack(side="left", padx=5)
        ttk.Button(btns, text="🔄 Refresh", command=self.load_cleaners).pack(side="right", padx=5)

        # Table
        cols = ("id", "name", "phone", "email", "default_rate")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.pack(expand=True, fill="both", padx=8, pady=8)

        headers = {
            "id": "ID",
            "name": "Name",
            "phone": "Phone",
            "email": "Email",
            "default_rate": "Default Rate (NOK)",
        }

        for c in cols:
            self.tree.heading(c, text=headers.get(c, c.title()))
            if c == "id":
                self.tree.column(c, width=70, anchor="center")
            elif c == "default_rate":
                self.tree.column(c, width=140, anchor="e")
            elif c == "phone":
                self.tree.column(c, width=140, anchor="w")
            elif c == "email":
                self.tree.column(c, width=220, anchor="w")
            else:
                self.tree.column(c, width=200, anchor="w")

        self.tree.bind("<Double-1>", lambda _e: self.edit_cleaner())

    def load_cleaners(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name,
                   COALESCE(phone,''),
                   COALESCE(email,''),
                   COALESCE(default_rate,0)
            FROM cleaners
            ORDER BY name
        """)
        rows = cur.fetchall()
        conn.close()

        for cid, name, phone, email, rate in rows:
            self.tree.insert("", "end", values=(
                cid,
                name,
                phone,
                email,
                f"{float(rate or 0):.2f}"
            ))

    def _get_selected_cleaner_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return int(self.tree.item(sel[0])["values"][0])

    def add_cleaner(self):
        self.open_form()

    def edit_cleaner(self):
        cid = self._get_selected_cleaner_id()
        if not cid:
            messagebox.showerror("Error", "Select a cleaner first")
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, COALESCE(phone,''), COALESCE(email,''), COALESCE(default_rate,0)
            FROM cleaners
            WHERE id=?
        """, (cid,))
        row = cur.fetchone()
        conn.close()

        if not row:
            messagebox.showerror("Error", "Cleaner not found")
            return

        self.open_form(row)

    def select_cleaner_by_id(self, cleaner_id: int) -> None:
        self.load_cleaners()
        for item in self.tree.get_children():
            vals = self.tree.item(item).get("values", [])
            if vals and int(vals[0]) == int(cleaner_id):
                self.tree.selection_set(item)
                self.tree.focus(item)
                self.tree.see(item)
                return


    def select_cleaner_by_id(self, cleaner_id: int) -> None:
        """Select a cleaner row in the table by DB id (used by other tabs)."""
    # Ensure list is loaded
        self.load_cleaners()

    # Find the matching row
        for item in self.tree.get_children():
            vals = self.tree.item(item).get("values", [])
            if not vals:
                continue
            try:
                cid = int(vals[0])
            except Exception:
                continue

            if cid == int(cleaner_id):
                self.tree.selection_set(item)
                self.tree.focus(item)
                self.tree.see(item)
                return


    def delete_cleaner(self):
        cid = self._get_selected_cleaner_id()
        if not cid:
            messagebox.showerror("Error", "Select a cleaner first")
            return

        if not messagebox.askyesno("Confirm", "Delete this cleaner?"):
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        # Optional safety: unassign from schedules
        cur.execute("UPDATE cleaning_schedule SET cleaner_id=NULL WHERE cleaner_id=?", (cid,))
        cur.execute("DELETE FROM cleaners WHERE id=?", (cid,))

        conn.commit()
        conn.close()

        self.load_cleaners()
        messagebox.showinfo("Deleted", "Cleaner deleted successfully.")

    def open_form(self, data=None):
        # data: (id, name, phone, email, default_rate)
        win = tk.Toplevel(self)
        win.title("Cleaner")
        win.geometry("380x360")
        win.resizable(False, False)

        ttk.Label(win, text="Name").pack(pady=(12, 2))
        name_entry = ttk.Entry(win)
        name_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Phone").pack(pady=(10, 2))
        phone_entry = ttk.Entry(win)
        phone_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Email").pack(pady=(10, 2))
        email_entry = ttk.Entry(win)
        email_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Default Rate (NOK)").pack(pady=(10, 2))
        rate_entry = ttk.Entry(win)
        rate_entry.pack(fill="x", padx=12)

        # Prefill
        if data:
            _cid, name, phone, email, rate = data
            name_entry.insert(0, name or "")
            phone_entry.insert(0, phone or "")
            email_entry.insert(0, email or "")
            rate_entry.insert(0, str(rate or 0))
        else:
            rate_entry.insert(0, "0")

        def save():
            name = name_entry.get().strip()
            phone = phone_entry.get().strip()
            email = email_entry.get().strip()
            try:
                rate = float(rate_entry.get().strip() or 0)
            except ValueError:
                messagebox.showerror("Error", "Default rate must be a number")
                return

            if not name:
                messagebox.showerror("Error", "Name is required")
                return

            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            if data:
                cid = int(data[0])
                cur.execute("""
                    UPDATE cleaners
                    SET name=?, phone=?, email=?, default_rate=?
                    WHERE id=?
                """, (name, phone, email, rate, cid))
            else:
                cur.execute("""
                    INSERT INTO cleaners (name, phone, email, default_rate)
                    VALUES (?, ?, ?, ?)
                """, (name, phone, email, rate))

            conn.commit()
            conn.close()

            self.load_cleaners()
            win.destroy()
            messagebox.showinfo("Saved", "Cleaner saved successfully ✅")

        ttk.Button(win, text="💾 Save", command=save).pack(pady=18)
