import os
import sqlite3
import datetime
import xml.etree.ElementTree as ET

from data.database import DB_PATH, get_company_settings
from utils.app_paths import get_reports_dir

def export_saft_xml(date_from: str, date_to: str):
    """
    Generate a simple SAF-T style XML export from the current accounting database.
    This version matches the current schema:
      - accounts.account_no
      - journal_entries
      - journal_lines.account_no
    """
    settings = get_company_settings() or {}
    company_name = (settings.get("company_name") or "Articpure").strip()
    org_number = (settings.get("org_no") or "936919952").strip()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    root = ET.Element("AuditFile")

    # ---------------- Header ----------------
    header = ET.SubElement(root, "Header")
    ET.SubElement(header, "AuditFileVersion").text = "1.10"
    ET.SubElement(header, "CompanyName").text = company_name
    ET.SubElement(header, "CompanyID").text = org_number
    ET.SubElement(header, "DefaultCurrencyCode").text = "NOK"
    ET.SubElement(header, "DateCreated").text = datetime.datetime.now().isoformat()

    # ---------------- MasterFiles ----------------
    master = ET.SubElement(root, "MasterFiles")

    # Accounts
    accounts_el = ET.SubElement(master, "GeneralLedgerAccounts")

    cur.execute("""
        SELECT account_no, name
        FROM accounts
        ORDER BY account_no
    """)
    for account_no, name in cur.fetchall():
        acc = ET.SubElement(accounts_el, "Account")
        ET.SubElement(acc, "AccountID").text = str(account_no)
        ET.SubElement(acc, "AccountDescription").text = str(name or f"Account {account_no}")

    # Customers (from apartments)
    customers_el = ET.SubElement(master, "Customers")
    cur.execute("""
        SELECT id, COALESCE(name, '')
        FROM apartments
        ORDER BY name
    """)
    for apt_id, name in cur.fetchall():
        cust = ET.SubElement(customers_el, "Customer")
        ET.SubElement(cust, "CustomerID").text = str(apt_id)
        ET.SubElement(cust, "CustomerName").text = str(name or f"Customer {apt_id}")

    # Suppliers (from expenses)
    suppliers_el = ET.SubElement(master, "Suppliers")
    cur.execute("""
        SELECT DISTINCT COALESCE(supplier, '')
        FROM expenses
        WHERE COALESCE(supplier, '') <> ''
        ORDER BY supplier
    """)
    supplier_rows = [r[0] for r in cur.fetchall()]
    for idx, supplier_name in enumerate(supplier_rows, start=1):
        sup = ET.SubElement(suppliers_el, "Supplier")
        ET.SubElement(sup, "SupplierID").text = f"S{idx}"
        ET.SubElement(sup, "SupplierName").text = supplier_name

    # ---------------- GeneralLedgerEntries ----------------
    ledger = ET.SubElement(root, "GeneralLedgerEntries")

    cur.execute("""
        SELECT COUNT(*)
        FROM journal_entries
        WHERE entry_date BETWEEN ? AND ?
    """, (date_from, date_to))
    entry_count = cur.fetchone()[0] or 0
    ET.SubElement(ledger, "NumberOfEntries").text = str(entry_count)

    journal = ET.SubElement(ledger, "Journal")
    ET.SubElement(journal, "JournalID").text = "GEN"
    ET.SubElement(journal, "Description").text = "General Journal"

    cur.execute("""
        SELECT id, entry_date, description
        FROM journal_entries
        WHERE entry_date BETWEEN ? AND ?
        ORDER BY entry_date, id
    """, (date_from, date_to))
    entries = cur.fetchall()

    for entry_id, entry_date, description in entries:
        t = ET.SubElement(journal, "Transaction")
        ET.SubElement(t, "TransactionID").text = str(entry_id)
        ET.SubElement(t, "TransactionDate").text = str(entry_date or "")
        ET.SubElement(t, "Description").text = str(description or "")

        cur.execute("""
            SELECT account_no, debit, credit
            FROM journal_lines
            WHERE entry_id = ?
            ORDER BY id
        """, (entry_id,))
        lines = cur.fetchall()

        for account_no, debit, credit in lines:
            line = ET.SubElement(t, "Line")
            ET.SubElement(line, "AccountID").text = str(account_no)

            debit_val = float(debit or 0)
            credit_val = float(credit or 0)

            if debit_val != 0:
                ET.SubElement(line, "DebitAmount").text = f"{debit_val:.2f}"

            if credit_val != 0:
                ET.SubElement(line, "CreditAmount").text = f"{credit_val:.2f}"

    conn.close()

    os.makedirs("reports", exist_ok=True)
    filename = f"reports/saft_export_{datetime.date.today()}.xml"

    tree = ET.ElementTree(root)
    tree.write(filename, encoding="utf-8", xml_declaration=True)

    return filename