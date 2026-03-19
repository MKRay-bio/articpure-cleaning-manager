import tkinter as tk
from tkinter import ttk
import calendar
from datetime import datetime
from database.db import connect_db


class MonthCalendar(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.current_date = datetime.today()
        self.build_ui()
        self.load_calendar()

    def build_ui(self):
        header = ttk.Frame(self)
        header.pack(pady=5)

        ttk.Button(header, text="<", command=self.prev_month).pack(side="left")
        self.month_label = ttk.Label(header, font=("Arial", 14))
        self.month_label.pack(side="left", padx=10)
        ttk.Button(header, text=">", command=self.next_month).pack(side="left")

        self.calendar_frame = ttk.Frame(self)
        self.calendar_frame.pack()

    def load_calendar(self):
        for widget in self.calendar_frame.winfo_children():
            widget.destroy()

        year = self.current_date.year
        month = self.current_date.month
        self.month_label.config(text=self.current_date.strftime("%B %Y"))

        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for i, day in enumerate(days):
            ttk.Label(self.calendar_frame, text=day).grid(row=0, column=i)

        month_cal = calendar.monthcalendar(year, month)
        cleanings = self.get_cleanings(year, month)

        for r, week in enumerate(month_cal, start=1):
            for c, day in enumerate(week):
                if day == 0:
                    continue
                text = str(day)
                if day in cleanings:
                    text += "\n" + ", ".join(cleanings[day])
                ttk.Label(self.calendar_frame, text=text, relief="ridge", width=12).grid(row=r, column=c)

    def get_cleanings(self, year, month):
        conn = connect_db()
        cur = conn.cursor()
        cur.execute(
            "SELECT name, cleaning_date FROM apartments"
        )

        data = {}
        for name, date_str in cur.fetchall():
            d = datetime.fromisoformat(date_str)
            if d.year == year and d.month == month:
                data.setdefault(d.day, []).append(name)

        conn.close()
        return data

    def prev_month(self):
        month = self.current_date.month - 1 or 12
        year = self.current_date.year - 1 if month == 12 else self.current_date.year
        self.current_date = self.current_date.replace(year=year, month=month)
        self.load_calendar()

    def next_month(self):
        month = self.current_date.month + 1 if self.current_date.month < 12 else 1
        year = self.current_date.year + 1 if month == 1 else self.current_date.year
        self.current_date = self.current_date.replace(year=year, month=month)
        self.load_calendar()
