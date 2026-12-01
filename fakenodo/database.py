import os
import sqlite3
import tempfile


def _can_create_or_write(directory: str) -> bool:
    current = os.path.abspath(directory)
    while not os.path.exists(current):
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent
    return os.path.isdir(current) and os.access(current, os.W_OK | os.X_OK)


def get_db_path():
    configured = os.getenv("FAKENODO_DB_PATH")
    if configured:
        return configured
    default_dir = "/data"
    if _can_create_or_write(default_dir):
        return "/data/fakenodo.db"
    return os.path.join(tempfile.gettempdir(), "fakenodo.db")


def get_connection():
    db_path = get_db_path()
    parent_dir = os.path.dirname(db_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn
