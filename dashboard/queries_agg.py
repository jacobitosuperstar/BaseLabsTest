"""
queries_agg.py — Dashboard queries against the pre-computed products_agg table.

All reads go to SQLite directly via sqlite3 — no DuckDB join per request.
Brands are derived by GROUP BY vendor_name on products_agg.
"""

import sqlite3

PAGE_SIZE = 25


def as_dicts(cursor: sqlite3.Cursor) -> list[dict]:
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def extract_total(rows: list[dict]) -> int:
    if not rows:
        return 0
    total = int(rows[0]["total_count"])
    for row in rows:
        del row["total_count"]
    return total


# ── Summary ────────────────────────────────────────────────────────────────────


def summary_stats(con: sqlite3.Connection) -> dict:
    row = con.execute("""
        SELECT
            ROUND(SUM(total_revenue), 2)                                    AS total_revenue,
            ROUND(SUM(total_profit),  2)                                    AS total_profit,
            ROUND(SUM(total_profit) / NULLIF(SUM(total_revenue), 0) * 100, 2) AS overall_margin
        FROM products_agg
    """).fetchone()
    return {
        "total_revenue":  row[0] or 0.0,
        "total_profit":   row[1] or 0.0,
        "overall_margin": row[2] or 0.0,
    }


# ── Products ───────────────────────────────────────────────────────────────────


def top_products_by_profit(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT *, COUNT(*) OVER () AS total_count
        FROM products_agg
        WHERE total_revenue > 0
        ORDER BY total_profit DESC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)


def top_products_by_margin(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT *, COUNT(*) OVER () AS total_count
        FROM products_agg
        WHERE total_revenue > 0
        ORDER BY margin_pct DESC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)


def losing_products(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT *, COUNT(*) OVER () AS total_count
        FROM products_agg
        WHERE total_profit < 0
        ORDER BY total_profit ASC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)


# ── Brands ─────────────────────────────────────────────────────────────────────


def top_brands_by_profit(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT
            vendor_name,
            CAST(SUM(total_quantity) AS INTEGER)                            AS total_quantity,
            ROUND(SUM(total_revenue), 2)                                    AS total_revenue,
            ROUND(SUM(total_cost),    2)                                    AS total_cost,
            ROUND(SUM(total_profit),  2)                                    AS total_profit,
            ROUND(SUM(total_profit) / NULLIF(SUM(total_revenue), 0) * 100, 2) AS margin_pct,
            COUNT(*) OVER ()                                                AS total_count
        FROM products_agg
        GROUP BY vendor_name
        HAVING SUM(total_revenue) > 0
        ORDER BY SUM(total_profit) DESC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)


def top_brands_by_margin(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT
            vendor_name,
            CAST(SUM(total_quantity) AS INTEGER)                            AS total_quantity,
            ROUND(SUM(total_revenue), 2)                                    AS total_revenue,
            ROUND(SUM(total_cost),    2)                                    AS total_cost,
            ROUND(SUM(total_profit),  2)                                    AS total_profit,
            ROUND(SUM(total_profit) / NULLIF(SUM(total_revenue), 0) * 100, 2) AS margin_pct,
            COUNT(*) OVER ()                                                AS total_count
        FROM products_agg
        GROUP BY vendor_name
        HAVING SUM(total_revenue) > 0
        ORDER BY SUM(total_profit) / NULLIF(SUM(total_revenue), 0) DESC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)


def losing_brands(
    con: sqlite3.Connection,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], int]:
    offset = (page - 1) * page_size
    cur = con.execute("""
        SELECT
            vendor_name,
            CAST(SUM(total_quantity) AS INTEGER)                            AS total_quantity,
            ROUND(SUM(total_revenue), 2)                                    AS total_revenue,
            ROUND(SUM(total_cost),    2)                                    AS total_cost,
            ROUND(SUM(total_profit),  2)                                    AS total_profit,
            ROUND(SUM(total_profit) / NULLIF(SUM(total_revenue), 0) * 100, 2) AS margin_pct,
            COUNT(*) OVER ()                                                AS total_count
        FROM products_agg
        GROUP BY vendor_name
        HAVING SUM(total_profit) < 0
        ORDER BY SUM(total_profit) ASC
        LIMIT ? OFFSET ?
    """, [page_size, offset])
    rows = as_dicts(cur)
    return rows, extract_total(rows)
