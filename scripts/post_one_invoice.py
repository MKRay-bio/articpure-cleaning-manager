import sqlite3
from data.database import DB_PATH, post_invoice_to_ledger

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT id FROM invoices ORDER BY id DESC LIMIT 1")
row = cur.fetchone()
conn.close()

if not row:
    print("No invoices found.")
else:
    invoice_id = row[0]
    print("Posting invoice:", invoice_id)
    post_invoice_to_ledger(invoice_id)
    print("Done.")
