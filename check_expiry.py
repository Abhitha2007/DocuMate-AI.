
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(
    BASE_DIR, "database", "documate.db"
)

print("Checking database:", DB_PATH)

conn = sqlite3.connect(DB_PATH)

cursor = conn.cursor()

cursor.execute("""
    SELECT name FROM sqlite_master
    WHERE type='table'
""")

tables = cursor.fetchall()

print("Available tables:", tables)

if ("documents",) in tables:
    cursor.execute("SELECT COUNT(*) FROM documents")
    print("Total documents:", cursor.fetchone()[0])

if ("alert_log",) in tables:
    cursor.execute("SELECT COUNT(*) FROM alert_log")
    print("Total email alerts:", cursor.fetchone()[0])

conn.close()
