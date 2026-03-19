import tkinter as tk
from tkinter import ttk, messagebox

from data.database import (
    list_overdue_invoices,
    get_invoice_customer_data,
    log_invoice_reminder
)

from utils.email_sender import send_text_email


class PaymentRemindersTab(ttk.Frame):

    def __init__(self, parent):
        super().__init__(parent)

        self.days_var = tk.StringVar(value="0")

        self.create_widgets()
        self.load_overdue()

    def create_widgets(self):

        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Payment Reminders", font=("Segoe UI", 14, "bold")).pack(side="left")

        ttk.Label(top, text="Minimum overdue days:").pack(side="left", padx=10)

        self.days_cb = ttk.Combobox(
            top,
            state="readonly",
            textvariable=self.days_var,
            values=["0", "3", "7", "14", "30"],
            width=6
        )
        self.days_cb.pack(side="left")
        self.days_cb.bind("<<ComboboxSelected>>", lambda e: self.load_overdue())

        ttk.Button(top, text="Refresh", command=self.load_overdue).pack(side="right")

        ttk.Button(top, text="Send Reminder", command=self.send_reminder).pack(side="right", padx=6)

        columns = (
            "invoice_id",
            "invoice_no",
            "invoice_date",
            "due_date",
            "customer",
            "email",
            "total",
            "overdue"
        )

        self.tree = ttk.Treeview(self, columns=columns, show="headings")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        headers = {
            "invoice_id": "ID",
            "invoice_no": "Invoice No",
            "invoice_date": "Invoice Date",
            "due_date": "Due Date",
            "customer": "Customer",
            "email": "Email",
            "total": "Total",
            "overdue": "Days Overdue"
        }

        for c in columns:
            self.tree.heading(c, text=headers[c])
            self.tree.column(c, width=120)

        self.tree.column("customer", width=200)
        self.tree.column("email", width=220)

    def selected_invoice(self):

        sel = self.tree.selection()

        if not sel:
            return None

        return int(self.tree.item(sel[0])["values"][0])

    def load_overdue(self):

        for row in self.tree.get_children():
            self.tree.delete(row)

        days = int(self.days_var.get())

        rows = list_overdue_invoices(days)

        for r in rows:

            invoice_id, inv_no, inv_date, due, customer, email, total, paid, overdue = r

            self.tree.insert("", "end", values=(
                invoice_id,
                inv_no,
                inv_date,
                due,
                customer,
                email,
                f"{float(total):.2f}",
                overdue
            ))

    def send_reminder(self):

        invoice_id = self.selected_invoice()

        if not invoice_id:
            messagebox.showerror("Error", "Select invoice first")
            return

        data = get_invoice_customer_data(invoice_id)

        if not data:
            messagebox.showerror("Error", "Invoice not found")
            return

        _, invoice_no, inv_date, due, total, customer, email = data

        if not email:
            messagebox.showerror("Error", "Customer email missing")
            return

        subject = f"Payment Reminder – Invoice {invoice_no}"

        body = f"""
Dear {customer},

Our records show invoice {invoice_no} for {total:.2f} NOK is overdue.

Invoice date: {inv_date}
Due date: {due}

Please arrange payment at your earliest convenience.

If payment has already been made please ignore this message.

Best regards
Accounts
"""

        if not messagebox.askyesno("Confirm", f"Send reminder to {email}?"):
            return

        try:
            send_text_email(email, subject, body)
            log_invoice_reminder(invoice_id, email, subject)

        except Exception as e:
            messagebox.showerror("Email Error", str(e))
            return

        messagebox.showinfo("Reminder Sent", f"Reminder sent to {email}")

        self.load_overdue()