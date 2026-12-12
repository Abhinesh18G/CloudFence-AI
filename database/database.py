"""SQLite helper for CloudFence AI.

Every call to get_connection() returns a NEW connection. Connections are never shared
between threads, which is the safe way to use SQLite in a multi-threaded server.
We use isolation_level=None so WE control transactions explicitly with BEGIN IMMEDIATE.
"""
import os
import sqlite3
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "schema.sql")


def default_db_path() -> str:
    return os.environ.get("CLOUDFENCE_DB", "cloudfence.db")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def get_connection(db_path: str = None) -> sqlite3.Connection:
    path = db_path or default_db_path()
    conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")  # durability: survive a crash
    return conn


def init_db(db_path: str = None) -> None:
    conn = get_connection(db_path)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
    finally:
        conn.close()


def reset_db(db_path: str = None) -> None:
    path = db_path or default_db_path()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(path + suffix)
        except FileNotFoundError:
            pass
    init_db(path)
