# ui/calendar_view.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import calendar
from datetime import date

from data.database import DB_PATH, post_invoice_to_ledger
from utils.cleaner_notifier import notify_cleaner_email


class CalendarView(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)

        self.current_year = date.today().year
        self.current_month = date.today().month

        self.style = ttk.Style()
        self.style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        self.style.configure("Treeview", font=("Segoe UI", 10), rowheight=25)
        self.style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)

        self.create_widgets()
        self.draw_calendar()

    # ---------- UI ----------
    def create_widgets(self):
        header = ttk.Frame(self)
        header.pack(fill="x", pady=5)

        ttk.Button(header, text="◀", width=3, command=self.prev_month).pack(side="left")
        self.month_label = ttk.Label(header, font=("Segoe UI", 14))
        self.month_label.pack(side="left", padx=10)
        ttk.Button(header, text="▶", width=3, command=self.next_month).pack(side="left")

        ttk.Button(header, text="➕ Add Cleaning", command=self.open_add_window).pack(side="right")

        self.calendar_frame = ttk.Frame(self)
        self.calendar_frame.pack(expand=True, fill="both", padx=10, pady=10)

    # ---------- Calendar ----------
    def draw_calendar(self):
        for widget in self.calendar_frame.winfo_children():
            widget.destroy()

        self.month_label.config(text=f"{calendar.month_name[self.current_month]} {self.current_year}")

        for i, dayname in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            ttk.Label(self.calendar_frame, text=dayname, font=("Segoe UI", 10, "bold")).grid(
                row=0, column=i, sticky="nsew"
            )

        month_days = calendar.monthcalendar(self.current_year, self.current_month)
        jobs = self.get_cleanings()

        for r, week in enumerate(month_days, start=1):
            for c, daynum in enumerate(week):
                if daynum == 0:
                    continue

                day_str = f"{self.current_year}-{self.current_month:02d}-{daynum:02d}"
                count = jobs.get(day_str, 0)

                color = (
                    "#ffffff" if count == 0 else
                    "#bbdefb" if count == 1 else
                    "#c8e6c9" if count <= 3 else
                    "#ffcdd2"
                )

                tk.Button(
                    self.calendar_frame,
                    text=str(daynum),
                    bg=color,
                    relief="ridge",
                    command=lambda d=day_str: self.show_day(d)
                ).grid(row=r, column=c, sticky="nsew", padx=2, pady=2)

        for i in range(7):
            self.calendar_frame.columnconfigure(i, weight=1)

    # ---------- Data ----------
    def _open_issue_for_schedule(self, schedule_id: int):
        """
        Open Issues tab and auto-fill schedule_id for a new issue.
        """
        root = self.winfo_toplevel()
        tabs = getattr(root, "tabs", None)

        if not tabs:
            messagebox.showerror(
                "Error",
                "Main tabs notebook not found.\n"
                "Please ensure app.py sets: root.tabs = tabs"
            )
            return

        issues_tab = None
        for tab_id in tabs.tabs():
            w = tabs.nametowidget(tab_id)
            if w.__class__.__name__ == "IssuesTab":
                issues_tab = w
                break

        if not issues_tab:
            messagebox.showerror("Error", "Issues tab not found.")
            return

        # switch to Issues tab
        tabs.select(issues_tab)

        # open add-issue window with schedule_id prefilled
        if hasattr(issues_tab, "_open_issue_form"):
            issues_tab._open_issue_form(existing=None)
            win = issues_tab.winfo_children()[-1]

            # try to prefill schedule_id entry
            for child in win.winfo_children():
                if isinstance(child, ttk.Entry):
                    child.delete(0, tk.END)
                    child.insert(0, str(schedule_id))
                    break

    def get_cleanings(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT cleaning_date, COUNT(*)
            FROM cleaning_schedule
            GROUP BY cleaning_date
        """)
        data = {row[0]: row[1] for row in cur.fetchall()}
        conn.close()
        return data

    def _reload_day_tree(self, tree, day):
        for r in tree.get_children():
            tree.delete(r)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT s.id, a.name, s.notes,
                   COALESCE(c.name, 'Not Assigned'),
                   COALESCE(s.cleaner_rate, 0)
            FROM cleaning_schedule s
            JOIN apartments a ON s.apartment_id = a.id
            LEFT JOIN cleaners c ON s.cleaner_id = c.id
            WHERE s.cleaning_date = ?
            ORDER BY a.name
        """, (day,))
        rows = cur.fetchall()
        conn.close()

        for row in rows:
            tree.insert("", "end", values=row)

    def _notify_cleaner_assignment(
        self,
        cleaner_id: int,
        clean_date: str,
        apartment_id: int,
        cleaning_type: str,
        notes: str,
        cleaner_rate: float
    ):
        """
        Sends an assignment email to the cleaner (EMAIL only).
        Safe: will never crash the app. Returns list of warning strings.
        """
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            # Apartment details
            cur.execute("""
                SELECT name, address, COALESCE(area_m2,0), COALESCE(bedrooms,0), COALESCE(bathrooms,0)
                FROM apartments
                WHERE id=?
            """, (apartment_id,))
            apt = cur.fetchone()
            apt_name, apt_address, area_m2, bedrooms, bathrooms = apt if apt else ("", "", 0, 0, 0)

            # Cleaner details
            cur.execute("""
                SELECT COALESCE(name,''), COALESCE(email,''), COALESCE(phone,'')
                FROM cleaners
                WHERE id=?
            """, (cleaner_id,))
            cl = cur.fetchone()
            conn.close()

            if not cl:
                return ["Cleaner not found in database."]

            cleaner_name, cleaner_email, _cleaner_phone = cl
            cleaner_email = (cleaner_email or "").strip()

            if not cleaner_email:
                return [f"Cleaner '{cleaner_name or cleaner_id}' has no email saved."]

            subject = f"🧹 Cleaning Assignment – {clean_date} | Articpure"
            msg = (
                f"Hello {cleaner_name or 'Cleaner'},\n\n"
                f"You have been assigned a cleaning job.\n\n"
                f"📅 Date: {clean_date}\n"
                f"🏠 Apartment: {apt_name}\n"
                f"📍 Address: {apt_address}\n"
                f"📐 Area: {area_m2} m²\n"
                f"🛏 Bedrooms: {bedrooms}\n"
                f"🚿 Bathrooms: {bathrooms}\n"
                f"🧽 Cleaning type: {cleaning_type}\n"
                f"💰 Cleaner rate: {cleaner_rate:.2f} NOK\n"
            )

            if notes.strip():
                msg += f"\n📝 Notes:\n{notes.strip()}\n"

            msg += "\nRegards,\nArticpure\n"

            errors = notify_cleaner_email(cleaner_email, subject, msg)
            return errors or []

        except Exception as e:
            return [f"Cleaner notification failed: {e}"]

    # ---------- Day View ----------
    def show_day(self, day):
        win = tk.Toplevel(self)
        win.title(f"Cleanings on {day}")
        win.geometry("700x350")

        tree = ttk.Treeview(win, columns=("id", "apartment", "notes", "cleaner", "rate"), show="headings")
        tree.heading("id", text="ID")
        tree.heading("apartment", text="Apartment")
        tree.heading("notes", text="Notes")
        tree.heading("cleaner", text="Cleaner")
        tree.heading("rate", text="Cleaner Rate")
        tree.pack(expand=True, fill="both", padx=10, pady=10)

        self._reload_day_tree(tree, day)

        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill="x", padx=10, pady=5)

        def open_issue():
            sel = tree.selection()
            if not sel:
                messagebox.showerror("Error", "Select a schedule first.")
                return
            schedule_id = int(tree.item(sel[0])["values"][0])
            self._open_issue_for_schedule(schedule_id)

        ttk.Button(btn_frame, text="✏️ Edit", command=lambda: self.edit_schedule(tree, day)).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="🗑 Delete", command=lambda: self.delete_schedule(tree, day)).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="⚠️ Issue", command=open_issue).pack(side="right", padx=5)

        
    # ---------- Edit Schedule ----------
    def edit_schedule(self, tree, day):
        messagebox.showinfo("Edit", "Edit feature remains unchanged (you can expand later).")

    # ---------- Delete Schedule ----------
    def delete_schedule(self, tree, day):
        selected = tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select a schedule to delete")
            return

        if not messagebox.askyesno("Confirm", "Delete this schedule?"):
            return

        schedule_id = tree.item(selected[0])["values"][0]

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("DELETE FROM cleaning_schedule WHERE id=?", (schedule_id,))
        conn.commit()
        conn.close()

        tree.delete(selected[0])
        self.draw_calendar()

    # ---------- Add Cleaning ----------
    def open_add_window(self):
        win = tk.Toplevel(self)
        win.title("Add Cleaning")
        win.geometry("420x660")
        win.resizable(False, False)

        # ----- Fields -----
        ttk.Label(win, text="Apartment").pack(pady=(10, 2))
        apartment_cb = ttk.Combobox(win, state="readonly")
        apartment_cb.pack(fill="x", padx=12)

        ttk.Label(win, text="Date (YYYY-MM-DD)").pack(pady=(10, 2))
        date_entry = ttk.Entry(win)
        date_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Cleaning Type").pack(pady=(10, 2))
        type_cb = ttk.Combobox(win, state="readonly", values=["Regular", "Full", "Deep", "Maintenance"])
        type_cb.current(0)
        type_cb.pack(fill="x", padx=12)

        ttk.Label(win, text="Quantity").pack(pady=(10, 2))
        qty_entry = ttk.Entry(win)
        qty_entry.insert(0, "1")
        qty_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Unit Price (NOK)").pack(pady=(10, 2))
        price_entry = ttk.Entry(win)
        price_entry.insert(0, "500")
        price_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="VAT %").pack(pady=(10, 2))
        vat_entry = ttk.Entry(win)
        vat_entry.insert(0, "12")  # default 12%
        vat_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Assign Cleaner (optional)").pack(pady=(10, 2))
        cleaner_cb = ttk.Combobox(win, state="readonly")
        cleaner_cb.pack(fill="x", padx=12)

        ttk.Label(win, text="Cleaner Pay Rate (NOK)").pack(pady=(10, 2))
        cleaner_rate_entry = ttk.Entry(win)
        cleaner_rate_entry.insert(0, "0")
        cleaner_rate_entry.pack(fill="x", padx=12)

        ttk.Label(win, text="Notes").pack(pady=(10, 2))
        notes_entry = ttk.Entry(win)
        notes_entry.pack(fill="x", padx=12)

        # ----- Load apartments + cleaners -----
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("SELECT id, name, COALESCE(email,'') FROM apartments ORDER BY name")
        apartments = cur.fetchall()

        cur.execute("SELECT id, name, COALESCE(default_rate,0) FROM cleaners ORDER BY name")
        cleaners = cur.fetchall()

        conn.close()

        if not apartments:
            messagebox.showwarning(
                "No apartments",
                "No apartments found.\n\nPlease add an apartment first in the Apartments tab."
            )
            win.destroy()
            return

        apt_map = {name: (aid, email) for (aid, name, email) in apartments}
        apartment_cb["values"] = list(apt_map.keys())
        apartment_cb.current(0)  # prevents KeyError: ''

        cleaner_map = {name: (cid, rate) for (cid, name, rate) in cleaners}
        cleaner_cb["values"] = list(cleaner_map.keys())
        cleaner_cb.set("")

        def auto_fill_rate(_event=None):
            name = cleaner_cb.get().strip()
            if name and name in cleaner_map:
                _cid, rate = cleaner_map[name]
                cleaner_rate_entry.delete(0, tk.END)
                cleaner_rate_entry.insert(0, str(rate))

        cleaner_cb.bind("<<ComboboxSelected>>", auto_fill_rate)

        # ✅ SAVE MUST BE INSIDE open_add_window
        def save():
            apt_name = apartment_cb.get().strip()
            if not apt_name:
                messagebox.showerror("Error", "Select apartment")
                return

            clean_date = date_entry.get().strip()
            if not clean_date:
                messagebox.showerror("Error", "Enter cleaning date (YYYY-MM-DD)")
                return

            try:
                qty = float(qty_entry.get() or 0)
                unit_price = float(price_entry.get() or 0)
                vat_percent = float(vat_entry.get() or 0)
                cleaner_rate = float(cleaner_rate_entry.get() or 0)
            except ValueError:
                messagebox.showerror("Error", "Quantity, price, VAT and cleaner rate must be numbers")
                return

            apt_id, _apt_email = apt_map[apt_name]
            cleaning_type = type_cb.get().strip() or "Regular"
            notes = notes_entry.get().strip()

            cleaner_id = None
            cleaner_name = cleaner_cb.get().strip()
            if cleaner_name:
                cleaner_id, _default_rate = cleaner_map[cleaner_name]

            net_amount = round(qty * unit_price, 2)
            vat_amount = round(net_amount * vat_percent / 100.0, 2)
            total_amount = round(net_amount + vat_amount, 2)

            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            # schedule
            cur.execute("""
                INSERT INTO cleaning_schedule
                (apartment_id, cleaning_date, notes, cleaner_id, cleaner_rate)
                VALUES (?, ?, ?, ?, ?)
            """, (apt_id, clean_date, notes, cleaner_id, cleaner_rate))

            # invoice
            cur.execute("""
                INSERT INTO invoices
                (apartment_id, cleaning_date, cleaning_type, qty, unit, unit_price,
                 net_amount, vat_percent, vat, total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                apt_id, clean_date, cleaning_type, qty, "Job", unit_price,
                net_amount, vat_percent, vat_amount, total_amount
            ))
            invoice_id = cur.lastrowid

            conn.commit()
            conn.close()

            # post invoice to ledger (safe)
            try:
                post_invoice_to_ledger(int(invoice_id))
            except Exception:
                pass

            # notify cleaner (safe)
            if cleaner_id:
                errors = self._notify_cleaner_assignment(
                    cleaner_id=cleaner_id,
                    clean_date=clean_date,
                    apartment_id=apt_id,
                    cleaning_type=cleaning_type,
                    notes=notes,
                    cleaner_rate=cleaner_rate
                )
                if errors:
                    messagebox.showwarning("Cleaner notification", "\n".join(errors))

            self.draw_calendar()
            win.destroy()
            messagebox.showinfo("Saved", f"Cleaning scheduled (Invoice #{invoice_id} created).")

        # ✅ BUTTON ALWAYS VISIBLE
        ttk.Button(win, text="💾 Save Cleaning", command=save).pack(pady=16)

    # ---------- Navigation ----------
    def prev_month(self):
        self.current_month -= 1
        if self.current_month == 0:
            self.current_month = 12
            self.current_year -= 1
        self.draw_calendar()

    def next_month(self):
        self.current_month += 1
        if self.current_month == 13:
            self.current_month = 1
            self.current_year += 1
        self.draw_calendar()
