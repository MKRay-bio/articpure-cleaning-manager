import tkinter as tk
from tkinter import ttk
from database.db import connect_db


class CalendarTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.build_ui()
        self.load_calendar()

    def build_ui(self):
        ttk.Label(
            self,
            text="Cleaning Calendar",
            font=("Segoe UI", 14, "bold")
        ).pack(pady=10)

        self.tree = ttk.Treeview(
            self,
            columns=("Date", "Apartment"),
            show="headings"
        )

        self.tree.heading("Date", text="Date")
        self.tree.heading("Apartment", text="Apartment")

        self.tree.column("Date", width=120)
        self.tree.column("Apartment", width=250)

        self.tree.pack(expand=True, fill="both", padx=10, pady=10)

    def load_calendar(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        conn = connect_db()
        cur = conn.cursor()

        cur.execute("""
            SELECT cleaning_date, name
            FROM apartments
            ORDER BY cleaning_date
        """)

        for date, name in cur.fetchall():
            self.tree.insert("", "end", values=(date, name))

        conn.close()
