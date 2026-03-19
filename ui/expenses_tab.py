import os
import shutil
import sqlite3
import subprocess
import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

from data.database import (
    DB_PATH,
    post_expense_to_ledger,
    delete_journal_by_source,
    upgrade_expenses_table,
    is_date_locked,
)

# -----------------------------------------
# Receipt storage configuration
# -----------------------------------------
from utils.app_paths import get_receipts_dir

RECEIPTS_DIR = get_receipts_dir()

ALLOWED_RECEIPT_EXTS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".pdf",
}


class ExpensesTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.receipt_source_path = ""
        self.create_widgets()
        self.load_apartments()
        self.load_expenses()

    def create_widgets(self):
        # ---------- Top form ----------
        form = ttk.LabelFrame(self, text="Add Expense / Investment")
        form.pack(fill="x", padx=10, pady=10)

        # Row 0
        ttk.Label(form, text="Date (YYYY-MM-DD)").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.date_entry = ttk.Entry(form, width=16)
        self.date_entry.grid(row=0, column=1, sticky="w", padx=6, pady=4)
        self.date_entry.insert(0, str(date.today()))

        ttk.Label(form, text="Supplier").grid(row=0, column=2, sticky="w", padx=6, pady=4)
        self.supplier_entry = ttk.Entry(form, width=25)
        self.supplier_entry.grid(row=0, column=3, sticky="ew", padx=6, pady=4)

        # Row 1
        ttk.Label(form, text="Description").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        self.desc_entry = ttk.Entry(form)
        self.desc_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=6, pady=4)

        # Row 2
        ttk.Label(form, text="Apartment (optional)").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        self.apartment_cb = ttk.Combobox(form, state="readonly")
        self.apartment_cb.grid(row=2, column=1, sticky="w", padx=6, pady=4)

        ttk.Label(form, text="Net (ex VAT)").grid(row=2, column=2, sticky="w", padx=6, pady=4)
        self.net_entry = ttk.Entry(form, width=12)
        self.net_entry.grid(row=2, column=3, sticky="w", padx=6, pady=4)
        self.net_entry.insert(0, "0")

        # Row 3
        ttk.Label(form, text="VAT %").grid(row=3, column=0, sticky="w", padx=6, pady=4)
        self.vat_percent_entry = ttk.Entry(form, width=12)
        self.vat_percent_entry.grid(row=3, column=1, sticky="w", padx=6, pady=4)
        self.vat_percent_entry.insert(0, "25")

        ttk.Label(form, text="Payment").grid(row=3, column=2, sticky="w", padx=6, pady=4)
        self.payment_cb = ttk.Combobox(form, state="readonly", values=["Bank", "Vipps", "Cash"])
        self.payment_cb.grid(row=3, column=3, sticky="w", padx=6, pady=4)
        self.payment_cb.set("Bank")

        # Row 4
        self.paid_var = tk.IntVar(value=1)
        ttk.Checkbutton(form, text="Paid", variable=self.paid_var).grid(row=4, column=0, sticky="w", padx=6, pady=4)

        self.calc_lbl = ttk.Label(form, text="VAT: 0.00 | Total: 0.00", font=("Segoe UI", 10, "bold"))
        self.calc_lbl.grid(row=4, column=1, columnspan=3, sticky="e", padx=6, pady=4)

        # Row 5 - receipt
        ttk.Label(form, text="Receipt / Bill").grid(row=5, column=0, sticky="w", padx=6, pady=4)

        receipt_row = ttk.Frame(form)
        receipt_row.grid(row=5, column=1, columnspan=3, sticky="ew", padx=6, pady=4)

        self.receipt_lbl = ttk.Label(receipt_row, text="No file selected", foreground="#555")
        self.receipt_lbl.pack(side="left", fill="x", expand=True)

        ttk.Button(receipt_row, text="Attach Receipt", command=self.attach_receipt).pack(side="left", padx=4)
        ttk.Button(receipt_row, text="Clear", command=self.clear_receipt).pack(side="left")

        # Buttons
        btns = ttk.Frame(form)
        btns.grid(row=6, column=0, columnspan=4, sticky="ew", padx=6, pady=8)

        ttk.Button(btns, text="➕ Add Expense", command=self.add_expense).pack(side="left", padx=5)
        ttk.Button(btns, text="✏️ Edit", command=self.edit_expense).pack(side="left", padx=5)
        ttk.Button(btns, text="🗑 Delete", command=self.delete_expense).pack(side="left", padx=5)
        ttk.Button(btns, text="📂 Open Receipt", command=self.open_selected_receipt).pack(side="left", padx=5)
        ttk.Button(btns, text="🔄 Refresh", command=self.load_expenses).pack(side="right", padx=5)

        form.columnconfigure(3, weight=1)

        # Live calculation
        self.net_entry.bind("<KeyRelease>", lambda _e: self.update_calc())
        self.vat_percent_entry.bind("<KeyRelease>", lambda _e: self.update_calc())

        # ---------- Table ----------
        columns = ("id", "date", "apartment", "supplier", "description", "net", "vat", "total", "paid", "receipt")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=12)
        self.tree.pack(expand=True, fill="both", padx=10, pady=10)

        for c in columns:
            self.tree.heading(c, text=c.title())
            self.tree.column(c, width=110)

        self.tree.column("id", width=60, anchor="center")
        self.tree.column("paid", width=70, anchor="center")
        self.tree.column("description", width=240)
        self.tree.column("supplier", width=150)
        self.tree.column("apartment", width=150)
        self.tree.column("receipt", width=90, anchor="center")

        self.update_calc()

    def update_calc(self):
        try:
            net = float(self.net_entry.get() or 0)
        except ValueError:
            net = 0.0
        try:
            vat_p = float(self.vat_percent_entry.get() or 0)
        except ValueError:
            vat_p = 0.0

        vat = round(net * vat_p / 100.0, 2)
        total = round(net + vat, 2)
        self.calc_lbl.config(text=f"VAT: {vat:.2f} | Total: {total:.2f}")

    def attach_receipt(self):
        path = filedialog.askopenfilename(
            title="Select receipt / bill / scanned copy",
            filetypes=[
                ("Receipt files", "*.jpg *.jpeg *.png *.webp *.pdf"),
                ("Images", "*.jpg *.jpeg *.png *.webp"),
                ("PDF files", "*.pdf"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return

        ext = Path(path).suffix.lower()
        if ext not in ALLOWED_RECEIPT_EXTS:
            messagebox.showerror("Invalid File", "Allowed files: JPG, JPEG, PNG, WEBP, PDF")
            return

        self.receipt_source_path = path
        self.receipt_lbl.config(text=Path(path).name, foreground="#000")

    def clear_receipt(self):
        self.receipt_source_path = ""
        self.receipt_lbl.config(text="No file selected", foreground="#555")

    def _copy_receipt_to_app_storage(self, source_path: str, expense_id: int) -> str:
        if not source_path:
            return ""

        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Receipt file not found: {src}")

        ext = src.suffix.lower()
        if ext not in ALLOWED_RECEIPT_EXTS:
            raise ValueError("Unsupported receipt file type")

        RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
        dest = RECEIPTS_DIR / f"expense_{expense_id}{ext}"

        shutil.copy2(src, dest)
        return str(dest)

    def _open_file_cross_platform(self, path: str):
        if not path or not os.path.exists(path):
            messagebox.showerror("Missing File", "Receipt file not found.")
            return

        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.run(["open", path], check=False)
            else:
                subprocess.run(["xdg-open", path], check=False)
        except Exception as e:
            messagebox.showerror("Open Error", str(e))

    def load_apartments(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM apartments ORDER BY name")
        rows = cur.fetchall()
        conn.close()

        self.apartment_map = {"General (no apartment)": None}
        for aid, name in rows:
            self.apartment_map[name] = aid

        self.apartment_cb["values"] = list(self.apartment_map.keys())
        self.apartment_cb.set("General (no apartment)")

    def load_expenses(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        try:
            cur.execute("""
                SELECT e.id, e.expense_date,
                       COALESCE(a.name, ''),
                       COALESCE(e.supplier, ''),
                       COALESCE(e.description, ''),
                       COALESCE(e.net_amount, 0),
                       COALESCE(e.vat, 0),
                       COALESCE(e.total, 0),
                       COALESCE(e.paid, 0),
                       COALESCE(e.receipt_path, '')
                FROM expenses e
                LEFT JOIN apartments a ON e.apartment_id = a.id
                ORDER BY e.expense_date DESC, e.id DESC
            """)
        except sqlite3.OperationalError as e:
            if "no such column" in str(e):
                conn.close()
                upgrade_expenses_table()
                conn = sqlite3.connect(DB_PATH)
                cur = conn.cursor()
                cur.execute("""
                    SELECT e.id, e.expense_date,
                           COALESCE(a.name, ''),
                           COALESCE(e.supplier, ''),
                           COALESCE(e.description, ''),
                           COALESCE(e.net_amount, 0),
                           COALESCE(e.vat, 0),
                           COALESCE(e.total, 0),
                           COALESCE(e.paid, 0),
                           COALESCE(e.receipt_path, '')
                    FROM expenses e
                    LEFT JOIN apartments a ON e.apartment_id = a.id
                    ORDER BY e.expense_date DESC, e.id DESC
                """)
            else:
                conn.close()
                raise

        rows = cur.fetchall()
        conn.close()

        for r in rows:
            paid_text = "Yes" if int(r[8] or 0) == 1 else "No"
            receipt_text = "Yes" if (r[9] or "").strip() else "No"
            self.tree.insert("", "end", values=(
                r[0],  # id
                r[1],  # date
                r[2],  # apartment
                r[3],  # supplier
                r[4],  # description
                f"{float(r[5] or 0):.2f}",  # net
                f"{float(r[6] or 0):.2f}",  # vat
                f"{float(r[7] or 0):.2f}",  # total
                paid_text,
                receipt_text,
            ))

    def _get_selected_expense_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showerror("Error", "Select an expense first")
            return None
        return int(self.tree.item(sel[0])["values"][0])

    def _get_expense_date(self, expense_id: int) -> str:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(expense_date,'') FROM expenses WHERE id=?", (int(expense_id),))
        row = cur.fetchone()
        conn.close()
        return (row[0] if row else "").strip()

    def _get_expense_receipt_path(self, expense_id: int) -> str:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(receipt_path,'') FROM expenses WHERE id=?", (int(expense_id),))
        row = cur.fetchone()
        conn.close()
        return (row[0] if row else "").strip()

    def add_expense(self):
        exp_date = self.date_entry.get().strip()
        supplier = self.supplier_entry.get().strip()
        desc = self.desc_entry.get().strip()

        if not exp_date or not desc:
            messagebox.showerror("Error", "Date and Description are required")
            return

        if is_date_locked(exp_date):
            messagebox.showerror("Locked", f"Date {exp_date} is in a locked period. Unlock the period to add expenses there.")
            return

        try:
            net = float(self.net_entry.get())
            vat_percent = float(self.vat_percent_entry.get())
        except ValueError:
            messagebox.showerror("Error", "Net and VAT% must be numbers")
            return

        vat = round(net * vat_percent / 100.0, 2)
        total = round(net + vat, 2)

        apt_name = self.apartment_cb.get()
        apartment_id = self.apartment_map.get(apt_name)

        paid = int(self.paid_var.get())
        payment_method = self.payment_cb.get() or "Bank"
        paid_date = exp_date if paid == 1 else None

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO expenses
            (expense_date, supplier, description, apartment_id,
             net_amount, vat_percent, vat, total,
             payment_method, paid, paid_date, receipt_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            exp_date, supplier, desc, apartment_id,
            net, vat_percent, vat, total,
            payment_method, paid, paid_date, ""
        ))
        expense_id = cur.lastrowid
        conn.commit()
        conn.close()

        try:
            if self.receipt_source_path:
                receipt_path = self._copy_receipt_to_app_storage(self.receipt_source_path, int(expense_id))
                conn = sqlite3.connect(DB_PATH)
                cur = conn.cursor()
                cur.execute("UPDATE expenses SET receipt_path=? WHERE id=?", (receipt_path, int(expense_id)))
                conn.commit()
                conn.close()
        except Exception as e:
            messagebox.showwarning("Receipt Warning", f"Expense saved, but receipt copy failed:\n{e}")

        try:
            post_expense_to_ledger(int(expense_id))
        except Exception as e:
            messagebox.showwarning("Accounting", f"Expense saved, but ledger posting failed:\n{e}")

        self.clear_receipt()
        self.load_expenses()
        messagebox.showinfo("Saved", f"Expense saved (ID {expense_id}).")

    def edit_expense(self):
        expense_id = self._get_selected_expense_id()
        if not expense_id:
            return

        # Lock check
        exp_date_for_lock = self._get_expense_date(expense_id)
        if exp_date_for_lock and is_date_locked(exp_date_for_lock):
            messagebox.showerror("Locked", f"Expense is in a locked period ({exp_date_for_lock}). Unlock the period to edit.")
            return

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT expense_date, supplier, description, apartment_id,
                   net_amount, vat_percent, paid, payment_method, COALESCE(receipt_path,'')
            FROM expenses
            WHERE id=?
        """, (expense_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            messagebox.showerror("Error", "Expense not found")
            return

        win = tk.Toplevel(self)
        win.title(f"Edit Expense #{expense_id}")
        win.geometry("480x460")
        win.resizable(False, False)

        fields = {}
        edit_receipt_path = {"path": row[8] or ""}

        def add_field(lbl, default=""):
            ttk.Label(win, text=lbl).pack(pady=(10, 2))
            e = ttk.Entry(win)
            e.pack(fill="x", padx=12)
            e.insert(0, str(default) if default is not None else "")
            fields[lbl] = e

        add_field("Date", row[0])
        add_field("Supplier", row[1])
        add_field("Description", row[2])
        add_field("Net (ex VAT)", row[4])
        add_field("VAT %", row[5])

        ttk.Label(win, text="Paid (1=Yes, 0=No)").pack(pady=(10, 2))
        paid_entry = ttk.Entry(win)
        paid_entry.pack(fill="x", padx=12)
        paid_entry.insert(0, str(row[6] if row[6] is not None else 1))

        ttk.Label(win, text="Payment Method").pack(pady=(10, 2))
        pay_entry = ttk.Entry(win)
        pay_entry.pack(fill="x", padx=12)
        pay_entry.insert(0, row[7] or "Bank")

        ttk.Label(win, text="Receipt / Bill").pack(pady=(10, 2))
        receipt_row = ttk.Frame(win)
        receipt_row.pack(fill="x", padx=12)

        receipt_lbl = ttk.Label(
            receipt_row,
            text=Path(edit_receipt_path["path"]).name if edit_receipt_path["path"] else "No file attached",
            foreground="#000" if edit_receipt_path["path"] else "#555"
        )
        receipt_lbl.pack(side="left", fill="x", expand=True)

        def choose_new_receipt():
            path = filedialog.askopenfilename(
                title="Select receipt / bill / scanned copy",
                filetypes=[
                    ("Receipt files", "*.jpg *.jpeg *.png *.webp *.pdf"),
                    ("Images", "*.jpg *.jpeg *.png *.webp"),
                    ("PDF files", "*.pdf"),
                    ("All files", "*.*"),
                ],
            )
            if not path:
                return

            ext = Path(path).suffix.lower()
            if ext not in ALLOWED_RECEIPT_EXTS:
                messagebox.showerror("Invalid File", "Allowed files: JPG, JPEG, PNG, WEBP, PDF")
                return

            edit_receipt_path["path"] = path
            receipt_lbl.config(text=Path(path).name, foreground="#000")

        def clear_edit_receipt():
            edit_receipt_path["path"] = ""
            receipt_lbl.config(text="No file attached", foreground="#555")

        ttk.Button(receipt_row, text="Replace", command=choose_new_receipt).pack(side="left", padx=4)
        ttk.Button(receipt_row, text="Clear", command=clear_edit_receipt).pack(side="left")

        def save_edit():
            new_date = fields["Date"].get().strip()

            if new_date and is_date_locked(new_date):
                messagebox.showerror("Locked", f"Date {new_date} is in a locked period. Unlock the period to save changes.")
                return

            try:
                net = float(fields["Net (ex VAT)"].get())
                vat_p = float(fields["VAT %"].get())
                paid = int(paid_entry.get())
            except ValueError:
                messagebox.showerror("Error", "Net/VAT must be numbers, Paid must be 0 or 1")
                return

            vat = round(net * vat_p / 100.0, 2)
            total = round(net + vat, 2)

            final_receipt_path = edit_receipt_path["path"]

            # If user selected an external file, copy it into receipts storage
            if final_receipt_path and not str(final_receipt_path).startswith(str(RECEIPTS_DIR)):
                try:
                    final_receipt_path = self._copy_receipt_to_app_storage(final_receipt_path, int(expense_id))
                except Exception as e:
                    messagebox.showerror("Receipt Error", f"Failed to save receipt:\n{e}")
                    return

            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("""
                UPDATE expenses
                SET expense_date=?, supplier=?, description=?,
                    net_amount=?, vat_percent=?, vat=?, total=?,
                    paid=?, paid_date=?, payment_method=?, receipt_path=?
                WHERE id=?
            """, (
                new_date,
                fields["Supplier"].get().strip(),
                fields["Description"].get().strip(),
                net, vat_p, vat, total,
                paid,
                new_date if paid == 1 else None,
                pay_entry.get().strip() or "Bank",
                final_receipt_path,
                expense_id
            ))
            conn.commit()
            conn.close()

            try:
                delete_journal_by_source("expense", int(expense_id))
                post_expense_to_ledger(int(expense_id))
            except Exception as e:
                messagebox.showwarning("Accounting", f"Expense updated, but ledger repost failed:\n{e}")

            self.load_expenses()
            win.destroy()
            messagebox.showinfo("Saved", "Expense updated successfully.")

        ttk.Button(win, text="💾 Save Changes", command=save_edit).pack(pady=16)

    def delete_expense(self):
        expense_id = self._get_selected_expense_id()
        if not expense_id:
            return

        # Lock check
        exp_date = self._get_expense_date(expense_id)
        if exp_date and is_date_locked(exp_date):
            messagebox.showerror("Locked", f"Expense is in a locked period ({exp_date}). Unlock the period to edit.")
            return

        if not messagebox.askyesno("Confirm", "Delete this expense?"):
            return

        receipt_path = self._get_expense_receipt_path(expense_id)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("DELETE FROM expenses WHERE id=?", (expense_id,))
        conn.commit()
        conn.close()

        try:
            delete_journal_by_source("expense", int(expense_id))
        except Exception:
            pass

        if receipt_path and os.path.exists(receipt_path):
            try:
                os.remove(receipt_path)
            except Exception:
                pass

        self.load_expenses()
        messagebox.showinfo("Deleted", "Expense deleted.")

    def open_selected_receipt(self):
        expense_id = self._get_selected_expense_id()
        if not expense_id:
            return

        receipt_path = self._get_expense_receipt_path(expense_id)
        if not receipt_path:
            messagebox.showinfo("No Receipt", "This expense has no attached receipt.")
            return

        self._open_file_cross_platform(receipt_path)

    def select_expense_by_id(self, expense_id: int) -> None:
        """Select an expense row in the table by DB id (used by Dashboard/Accounting)."""
        try:
            expense_id = int(expense_id)
        except Exception:
            return

        self.load_expenses()

        for item in self.tree.get_children():
            vals = self.tree.item(item).get("values", [])
            if not vals:
                continue
            try:
                row_id = int(vals[0])
            except Exception:
                continue
            if row_id == expense_id:
                self.tree.selection_set(item)
                self.tree.focus(item)
                self.tree.see(item)
                return