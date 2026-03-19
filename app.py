# app.py
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

from data.database import (
    init_db,
    upgrade_database,
    upgrade_expenses_table,
    upgrade_reviews_issues,
    upgrade_payment_reminders,
    upgrade_expense_receipts,
)

from utils.db_backup import create_db_backup
from utils.app_logger import setup_logging
from utils.resource_path import resource_path

from ui.dashboard_tab import DashboardTab
from ui.analytics_tab import AnalyticsTab
from ui.apartments_tab import ApartmentsTab
from ui.cleaners_tab import CleanersTab
from ui.calendar_view import CalendarView
from ui.invoice_tab import InvoiceTab
from ui.payment_reminders_tab import PaymentRemindersTab
from ui.cleaner_payout_tab import CleanerPayoutTab
from ui.monthly_report_tab import MonthlyReportTab
from ui.accounting_tab import AccountingTab
from ui.period_close_tab import PeriodCloseTab
from ui.expenses_tab import ExpensesTab
from ui.settings_tab import SettingsTab
from ui.reviews_tab import ReviewsTab
from ui.issues_tab import IssuesTab

logger = setup_logging()


def build_header(root: tk.Tk) -> None:
    header = ttk.Frame(root)
    header.pack(fill="x", pady=6)

    try:
        logo_img = Image.open(resource_path("assets/logo.png"))
        logo_img = logo_img.resize((48, 48))
        logo_photo = ImageTk.PhotoImage(logo_img)

        logo_label = ttk.Label(header, image=logo_photo)
        logo_label.image = logo_photo
        logo_label.pack(side="left", padx=(10, 8))
    except Exception:
        logger.exception("Failed to load logo")
        ttk.Label(header, text="🧼", font=("Segoe UI", 22)).pack(side="left", padx=(12, 8))

    ttk.Label(
        header,
        text="Articpure Cleaning Management",
        font=("Segoe UI", 18, "bold")
    ).pack(side="left")


def startup_database():
    logger.info("Initializing database")
    init_db()
    upgrade_database()
    upgrade_expenses_table()
    upgrade_reviews_issues()
    upgrade_payment_reminders()
    upgrade_expense_receipts()

    try:
        backup_path = create_db_backup()
        logger.info("Startup backup created: %s", backup_path)
    except Exception:
        logger.exception("Startup backup failed")


def main():
    try:
        startup_database()

        root = tk.Tk()
        root.title("Articpure Cleaning Manager")
        root.geometry("1200x760")
        root.minsize(1000, 650)

        try:
            app_icon = tk.PhotoImage(file=resource_path("assets/logo.png"))
            root.iconphoto(True, app_icon)
        except Exception:
            logger.exception("Failed to set window icon")

        build_header(root)

        tabs = ttk.Notebook(root)
        root.tabs = tabs
        tabs.pack(expand=True, fill="both")

        tabs.add(DashboardTab(tabs), text="Dashboard")
        tabs.add(AnalyticsTab(tabs), text="Analytics")
        tabs.add(ApartmentsTab(tabs), text="Apartments")
        tabs.add(CleanersTab(tabs), text="Cleaners")
        tabs.add(CalendarView(tabs), text="Schedule")
        tabs.add(InvoiceTab(tabs), text="Invoices")
        tabs.add(PaymentRemindersTab(tabs), text="Reminders")
        tabs.add(CleanerPayoutTab(tabs), text="Cleaner Payouts")
        tabs.add(MonthlyReportTab(tabs), text="Reports")
        tabs.add(AccountingTab(tabs), text="Accounting")
        tabs.add(PeriodCloseTab(tabs), text="Period Close")
        tabs.add(ExpensesTab(tabs), text="Expenses")
        tabs.add(SettingsTab(tabs), text="Settings")
        tabs.add(ReviewsTab(tabs), text="Reviews")
        tabs.add(IssuesTab(tabs), text="Issues")

        logger.info("Application started successfully")
        root.mainloop()

    except Exception as e:
        logger.exception("Fatal startup error")
        try:
            err_root = tk.Tk()
            err_root.withdraw()
            messagebox.showerror(
                "Startup Error",
                "The application failed to start.\n\n"
                f"{e}\n\n"
                "See logs/app.log for details."
            )
            err_root.destroy()
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()