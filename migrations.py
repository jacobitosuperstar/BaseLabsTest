"""
migrations.py — SQLite schema migrations.

SQL lives in migrations/up/ and migrations/down/.
Versions are tracked in the _migrations table.

Usage
-----
    uv run python migrations.py              # apply all pending migrations
    uv run python migrations.py --rollback   # roll back the latest migration
"""

import argparse
import logging
import sqlite3
from pathlib import Path

from settings import settings

logger = logging.getLogger(__name__)

ROOT = Path(__file__).parent
UP_DIR = ROOT / "migrations" / "up"
DOWN_DIR = ROOT / "migrations" / "down"


def open_connection() -> sqlite3.Connection:
    db_path = settings.database_url.removeprefix("sqlite:///")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=500")
    return con


def ensure_migrations_table(con: sqlite3.Connection) -> None:
    con.execute("""
        CREATE TABLE IF NOT EXISTS _migrations (
            version    INTEGER PRIMARY KEY,
            name       TEXT    NOT NULL,
            applied_at TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)
    con.commit()


def run_migrations() -> None:
    con = open_connection()
    ensure_migrations_table(con)

    applied = {row[0] for row in con.execute("SELECT version FROM _migrations")}

    sql_files = sorted(UP_DIR.glob("*.sql"))
    for path in sql_files:
        version = int(path.stem.split("_")[0])
        if version in applied:
            continue
        con.executescript(path.read_text())
        con.execute(
            "INSERT INTO _migrations (version, name) VALUES (?, ?)",
            (version, path.stem),
        )
        con.commit()
        logger.info("Migration v%d (%s) applied.", version, path.stem)
        print(f"  Applied: {path.stem}")

    con.close()


def rollback_latest() -> None:
    con = open_connection()
    ensure_migrations_table(con)

    row = con.execute(
        "SELECT version, name FROM _migrations ORDER BY version DESC LIMIT 1"
    ).fetchone()

    if row is None:
        print("  Nothing to roll back.")
        con.close()
        return

    version, name = row
    down_file = DOWN_DIR / f"{name}.sql"

    if not down_file.exists():
        print(f"  Down file not found: {down_file}")
        con.close()
        return

    con.executescript(down_file.read_text())
    con.execute("DELETE FROM _migrations WHERE version = ?", (version,))
    con.commit()
    logger.info("Migration v%d (%s) rolled back.", version, name)
    print(f"  Rolled back: {name}")

    con.close()


def rollback_all() -> None:
    while True:
        con = open_connection()
        ensure_migrations_table(con)
        row = con.execute(
            "SELECT version FROM _migrations ORDER BY version DESC LIMIT 1"
        ).fetchone()
        con.close()
        if row is None:
            break
        rollback_latest()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
    parser = argparse.ArgumentParser(description="Run or roll back migrations.")
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Roll back the latest applied migration.",
    )
    args = parser.parse_args()

    if args.rollback:
        rollback_latest()
    else:
        run_migrations()
