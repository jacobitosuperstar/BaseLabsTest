"""
db_populate.py — Load raw CSV data into the SQLite database.

This script only moves data — it does NOT compute profit or margins.
All business logic lives in the FastAPI app (dashboard/queries.py).

Architecture
------------
  DuckDB (all CPU cores)  →  queue  →  SQLite writer thread
                                          (one writer, WAL mode)

DuckDB reads and cleans the CSVs, streams rows in batches via fetchmany().
The writer thread reads those batches from a bounded queue and writes
to SQLite concurrently — CSV reading and SQLite writing are pipelined.

Cleaning applied in DuckDB SQL:
  - TRIM on vendor_name
  - Explicit type casts
  - WHERE filters drop zero/negative quantities, prices, and blank vendors

Usage
-----
    uv run python db_populate.py
    uv run python db_populate.py --create-user annie changeme
"""

import argparse
import queue
import sqlite3
import threading
import time
import tomllib
from pathlib import Path

import duckdb

from migrations import rollback_all, run_migrations


###########
# Config #
##########


ROOT = Path(__file__).parent

with open(ROOT / "config.toml", "rb") as f:
    config = tomllib.load(f)

DB_PATH: Path = ROOT / config["database"]["url"].removeprefix("sqlite:///")
SALES_DATA: Path = ROOT / config["data"]["sales_data_path"]

BATCH_SIZE: int = 50_000
DONE = object()  # sentinel that tells the writer thread to stop

SALES_COLS     = ["brand", "description", "vendor_name", "sales_quantity", "sales_dollars"]
PURCHASES_COLS = ["store", "brand", "description", "size", "vendor_name", "purchase_price", "quantity", "dollars"]


###########################
# Writer thread function #
##########################


def sqlite_writer(
    q: queue.Queue,
    db_path: str,
    rows_written: list[int],
    errors: list[Exception],
) -> None:
    """
    Reads (table, columns, batch) tuples from the queue and writes to SQLite.
    Each batch is its own transaction — the write lock is held as briefly as
    possible, friendly to WAL-mode concurrent readers.
    """
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=500")
    try:
        while True:
            item = q.get()
            if item is DONE:
                break
            table, columns, batch = item
            placeholders = ", ".join("?" * len(columns))
            sql = (
                f"INSERT INTO {table} ({', '.join(columns)})"
                f" VALUES ({placeholders})"
            )
            con.execute("BEGIN")
            con.executemany(sql, batch)
            con.execute("COMMIT")
            rows_written[0] += len(batch)
    except Exception as exc:
        errors.append(exc)
    finally:
        con.close()


def count_rows(duck: duckdb.DuckDBPyConnection, csv_path: str) -> int:
    """Fast row count for progress display — no WHERE filtering needed."""
    return duck.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{csv_path}')"
    ).fetchone()[0]


def stream_batches(
    cursor: duckdb.DuckDBPyConnection,
    q: queue.Queue,
    table: str,
    columns: list[str],
    total: int = 0,
) -> int:
    """
    Fetch DuckDB results in batches and put them on the writer queue.
    Blocks when the queue is full (back-pressure) to cap memory usage.
    Prints a live progress line if total is provided. Returns rows enqueued.
    """
    written = 0
    while True:
        batch = cursor.fetchmany(BATCH_SIZE)
        if not batch:
            break
        q.put((table, columns, batch))
        written += len(batch)
        if total:
            pct = written / total * 100
            print(
                f"    {written:>12,} / {total:,} => {pct:.1f}%",
                end="\r", flush=True,
            )
        else:
            print(f"    {written:>12,} rows", end="\r", flush=True)
    print()
    return written


###############
# Core Steps #
##############


def load_data(duck: duckdb.DuckDBPyConnection, q: queue.Queue) -> tuple[int, int]:
    sales_csv     = str(SALES_DATA / "SalesFINAL12312016.csv")
    purchases_csv = str(SALES_DATA / "PurchasesFINAL12312016.csv")

    # ── Sales ─────────────────────────────────────────────────────────────────
    print("  Counting sales rows…")
    total_sales = count_rows(duck, sales_csv)
    print(f"  Streaming {total_sales:,} sales → SQLite…")
    t0 = time.monotonic()
    cur = duck.execute(f"""
        SELECT
            Brand::INTEGER          AS brand,
            Description             AS description,
            TRIM(VendorName)        AS vendor_name,
            SalesQuantity::INTEGER  AS sales_quantity,
            SalesDollars::DOUBLE    AS sales_dollars
        FROM read_csv_auto('{sales_csv}')
        WHERE
            SalesQuantity  > 0
            AND SalesDollars   > 0
            AND Description    IS NOT NULL
            AND TRIM(VendorName) != ''
    """)
    n_sales = stream_batches(cur, q, "sales", SALES_COLS, total_sales)
    print(f"    → {n_sales:,} rows  ({time.monotonic() - t0:.1f}s)")

    # ── Purchases ─────────────────────────────────────────────────────────────
    print("  Counting purchases rows…")
    total_purchases = count_rows(duck, purchases_csv)
    print(f"  Streaming {total_purchases:,} purchases → SQLite…")
    t0 = time.monotonic()
    cur = duck.execute(f"""
        SELECT
            Store::INTEGER          AS store,
            Brand::INTEGER          AS brand,
            Description             AS description,
            Size                    AS size,
            TRIM(VendorName)        AS vendor_name,
            PurchasePrice::DOUBLE   AS purchase_price,
            Quantity::INTEGER       AS quantity,
            Dollars::DOUBLE         AS dollars
        FROM read_csv_auto('{purchases_csv}')
        WHERE
            Quantity    > 0
            AND Dollars     > 0
            AND Description IS NOT NULL
    """)
    n_purchases = stream_batches(cur, q, "purchases", PURCHASES_COLS, total_purchases)
    print(f"    → {n_purchases:,} rows  ({time.monotonic() - t0:.1f}s)")

    return n_sales, n_purchases


def create_user(username: str, password: str) -> None:
    """Create or update a user in the database."""
    import bcrypt

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    con = sqlite3.connect(str(DB_PATH))
    con.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)"
        " ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash",
        (username, hashed),
    )
    con.commit()
    con.close()
    print(f"  User '{username}' ready.")


AGG_COLS = [
    "brand", "description", "vendor_name",
    "total_quantity", "total_revenue",
    "purchase_dollars", "purchase_quantity",
    "total_cost", "total_profit", "margin_pct",
]


def populate_products_agg() -> int:
    """Pre-compute product aggregations and stream results into products_agg."""
    duck = duckdb.connect()
    duck.execute("LOAD sqlite")
    duck.execute(f"ATTACH '{DB_PATH}' AS db (TYPE sqlite)")

    cur = duck.execute("""
        WITH purch AS (
            SELECT
                brand,
                description,
                SUM(dollars)                             AS purchase_dollars,
                SUM(quantity)                            AS purchase_quantity,
                SUM(dollars) / NULLIF(SUM(quantity), 0) AS unit_cost
            FROM db.purchases
            GROUP BY brand, description
        )
        SELECT
            s.brand::INTEGER                                                       AS brand,
            s.description                                                          AS description,
            s.vendor_name                                                          AS vendor_name,
            SUM(s.sales_quantity)::INTEGER                                         AS total_quantity,
            ROUND(SUM(s.sales_dollars), 2)                                         AS total_revenue,
            ROUND(p.purchase_dollars, 2)                                           AS purchase_dollars,
            p.purchase_quantity::INTEGER                                           AS purchase_quantity,
            ROUND(SUM(s.sales_quantity) * p.unit_cost, 2)                         AS total_cost,
            ROUND(SUM(s.sales_dollars) - SUM(s.sales_quantity) * p.unit_cost, 2)  AS total_profit,
            ROUND(
                (SUM(s.sales_dollars) - SUM(s.sales_quantity) * p.unit_cost)
                / NULLIF(SUM(s.sales_dollars), 0) * 100, 2
            )                                                                      AS margin_pct
        FROM db.sales s
        INNER JOIN purch p ON s.brand = p.brand AND s.description = p.description
        GROUP BY s.brand, s.description, s.vendor_name, p.unit_cost, p.purchase_dollars, p.purchase_quantity
        HAVING SUM(s.sales_dollars) > 0
    """)

    q: queue.Queue = queue.Queue(maxsize=10)
    rows_written: list[int] = [0]
    errors: list[Exception] = []

    writer = threading.Thread(
        target=sqlite_writer,
        args=(q, str(DB_PATH), rows_written, errors),
        daemon=True,
        name="sqlite-writer-agg",
    )
    writer.start()

    try:
        n = stream_batches(cur, q, "products_agg", AGG_COLS)
    finally:
        q.put(DONE)
        duck.close()
        writer.join()

    if errors:
        raise RuntimeError("SQLite writer failed during aggregation") from errors[0]

    return n


#########
# Main #
########


def main() -> None:
    parser = argparse.ArgumentParser(description="Populate the database.")
    parser.add_argument(
        "--create-user",
        nargs=2,
        metavar=("USERNAME", "PASSWORD"),
        help="Create or update a user account after populating.",
    )
    args = parser.parse_args()

    t_total = time.monotonic()

    print("── Step 1: Rolling back existing schema")
    rollback_all()

    print("── Step 2: Applying migrations")
    run_migrations()

    # Bounded queue: at most 20 batches in flight.
    # Back-pressure prevents unbounded memory use if the writer is slower than DuckDB.
    q: queue.Queue = queue.Queue(maxsize=20)
    rows_written: list[int] = [0]
    errors: list[Exception] = []

    print("── Step 3: Starting SQLite writer thread")
    writer = threading.Thread(
        target=sqlite_writer,
        args=(q, str(DB_PATH), rows_written, errors),
        daemon=True,
        name="sqlite-writer",
    )
    writer.start()

    print("── Step 4: Streaming CSV data with DuckDB")
    duck = duckdb.connect()
    try:
        n_sales, n_purchases = load_data(duck, q)
    finally:
        q.put(DONE)
        duck.close()
        writer.join()

    if errors:
        raise RuntimeError("SQLite writer failed") from errors[0]

    print(
        f"\n  Sales: {n_sales:,}  |  Purchases: {n_purchases:,}"
        f"  |  Written: {rows_written[0]:,}"
        f"  |  Wall time: {time.monotonic() - t_total:.1f}s"
    )

    print("── Step 5: Pre-computing product aggregations")
    n_agg = populate_products_agg()
    print(f"    → {n_agg:,} products")

    username, password = args.create_user or (
        config["defaults"]["user"],
        config["defaults"]["password"],
    )
    print(f"── Step 6: Creating user '{username}'")
    create_user(username, password)

    print("\nDone. Run 'make run' to start the portal.")


if __name__ == "__main__":
    main()
