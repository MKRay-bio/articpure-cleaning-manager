import sqlite3
from data.database import DB_PATH

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('job_reviews','job_issues')")
print(cur.fetchall())
conn.close()
