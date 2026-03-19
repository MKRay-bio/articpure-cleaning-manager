import sqlite3
from data.database import DB_PATH

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("""
SELECT je.id, je.entry_date, je.description, jl.account_no, jl.debit, jl.credit
FROM journal_entries je
JOIN journal_lines jl ON jl.entry_id = je.id
ORDER BY je.id DESC, jl.id ASC
LIMIT 20
""")

rows = cur.fetchall()
conn.close()

for r in rows:
    print(r)
