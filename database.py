"""
database.py — Database connections.
"""

import sqlite3
from typing import Generator

from settings import settings


def db_path() -> str:
    return settings.database_url.removeprefix("sqlite:///")


def get_sqlite_db() -> Generator[sqlite3.Connection, None, None]:
    """
    Yield a sqlite3 connection for auth operations (users table only).
    check_same_thread=False is required because FastAPI runs sync dependencies
    in a thread pool — the connection may be created in a different thread
    than the one that uses it.
    """
    con = sqlite3.connect(db_path(), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=500")
    try:
        yield con
    finally:
        con.close()
