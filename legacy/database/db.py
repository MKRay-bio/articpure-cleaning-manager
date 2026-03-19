import sqlite3
from pathlib import Path

DB_PATH = Path("data/cleaning.db")


def connect_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = connect_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS apartments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        cleaning_date TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()
