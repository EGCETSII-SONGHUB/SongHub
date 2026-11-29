import os
import sqlite3


def get_db_path():
    return os.getenv(
        "FAKENODO_DB_PATH",
        "/data/fakenodo.db"
    )


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn
