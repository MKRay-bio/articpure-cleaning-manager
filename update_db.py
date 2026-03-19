import sqlite3
from data.database import DB_PATH

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("ALTER TABLE invoices ADD COLUMN pdf_path TEXT")
cur.execute("ALTER TABLE invoices ADD COLUMN sent INTEGER DEFAULT 0")

conn.commit()
conn.close()

print("Invoices table upgraded successfully")
