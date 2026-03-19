import sqlite3
from data.database import DB_PATH

print("DB:", DB_PATH)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

tables = ["accounts", "journal_entries", "journal_lines", "invoices"]
for t in tables:
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,))
    print(f"{t}:", "OK" if cur.fetchone() else "MISSING")

# show last 5 journal entries
cur.execute("""
    SELECT id, entry_date, description, source, source_id
    FROM journal_entries
    ORDER BY id DESC
    LIMIT 5
""")
print("\nLast journal entries:")
for r in cur.fetchall():
    print(r)

conn.close()
