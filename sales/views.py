"""
Sales CRUD routes.
"""

import sqlite3

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from database import get_sqlite_db
from templates_config import templates

router = APIRouter(tags=["sales"])


@router.get("/sales/new", response_class=HTMLResponse)
async def sale_form(
    request: Request,
    saved: int = Query(default=0),
    product_id: int = Query(default=0),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    products = db.execute(
        "SELECT id, description, vendor_name FROM products_agg ORDER BY description"
    ).fetchall()

    updated = None
    if saved and product_id:
        updated = db.execute(
            """SELECT description, vendor_name, total_quantity, total_revenue,
                      total_cost, total_profit, margin_pct
               FROM products_agg WHERE id = ?""",
            [product_id],
        ).fetchone()

    return templates.TemplateResponse(
        "sales_new.html",
        {
            "request": request,
            "products": [dict(p) for p in products],
            "saved": bool(saved),
            "updated": dict(updated) if updated else None,
        },
    )


@router.post("/sales/new")
async def sale_submit(
    request: Request,
    product_id: int = Form(...),
    sales_quantity: int = Form(...),
    sales_dollars: float = Form(...),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    row = db.execute(
        "SELECT brand, description, vendor_name FROM products_agg WHERE id = ?",
        [product_id],
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found.",
        )

    db.execute(
        "INSERT INTO sales (brand, description, vendor_name, sales_quantity, sales_dollars)"
        " VALUES (?, ?, ?, ?, ?)",
        [row["brand"], row["description"], row["vendor_name"], sales_quantity, sales_dollars],
    )

    db.execute(
        """
        UPDATE products_agg
        SET total_quantity = total_quantity + :sq,
            total_revenue  = total_revenue  + :sd,
            total_cost     = ROUND((total_quantity + :sq) * (purchase_dollars / purchase_quantity), 2),
            total_profit   = ROUND((total_revenue  + :sd) - (total_quantity + :sq) * (purchase_dollars / purchase_quantity), 2),
            margin_pct     = ROUND(
                ((total_revenue + :sd) - (total_quantity + :sq) * (purchase_dollars / purchase_quantity))
                / NULLIF(total_revenue + :sd, 0) * 100, 2)
        WHERE id = :id
        """,
        {"sq": sales_quantity, "sd": sales_dollars, "id": product_id},
    )

    db.commit()

    return RedirectResponse(
        url=f"/sales/new?saved=1&product_id={product_id}",
        status_code=303,
    )
