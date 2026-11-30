import os
import sqlite3


def get_db_path():
    return os.getenv("FAKENODO_DB_PATH", "/data/fakenodo.db")


def get_connection():
    db_path = get_db_path()
    parent_dir = os.path.dirname(db_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn
