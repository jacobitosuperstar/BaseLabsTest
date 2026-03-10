"""
Dashboard routes.
Auth is handled by the pipeline — no Depends(get_current_user) needed here.
"""

import sqlite3

import jwt
from fastapi import APIRouter, Cookie, Depends, Query, Request
from fastapi.responses import HTMLResponse

from dashboard import queries_agg as queries
from database import get_sqlite_db
from settings import settings
from templates_config import templates

router = APIRouter(tags=["dashboard"])


def get_username(access_token: str | None = Cookie(default=None)) -> str:
    """Extract username from already-validated JWT cookie."""
    if not access_token:
        return ""
    try:
        payload = jwt.decode(
            access_token, settings.secret_key, algorithms=[settings.algorithm]
        )
        return payload.get("sub", "")
    except Exception:
        return ""


def make_loader(page: int, page_size: int, total: int) -> dict:
    """Context for the Load-more row at the bottom of each table."""
    return {
        "next_page": page + 1,
        "has_more": page * page_size < total,
        "offset": (page - 1) * page_size,
        "page_size": page_size,
        "total": total,
    }


# ── Main dashboard ─────────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    username: str = Depends(get_username),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    stats = queries.summary_stats(db)
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "username": username, "stats": stats},
    )


# ── Products tab ───────────────────────────────────────────────────────────────

@router.get("/dashboard/tab/products", response_class=HTMLResponse)
async def tab_products(
    request: Request,
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    by_profit, total_profit = queries.top_products_by_profit(db, page_size=page_size)
    by_margin, total_margin = queries.top_products_by_margin(db, page_size=page_size)
    return templates.TemplateResponse(
        "partials/tab_products.html",
        {
            "request": request,
            "by_profit": by_profit,
            "by_margin": by_margin,
            "loader_profit": make_loader(1, page_size, total_profit),
            "loader_margin": make_loader(1, page_size, total_margin),
            "page_size": page_size,
        },
    )


@router.get("/dashboard/tab/products/rows/profit", response_class=HTMLResponse)
async def rows_products_profit(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.top_products_by_profit(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/products_profit.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )


@router.get("/dashboard/tab/products/rows/margin", response_class=HTMLResponse)
async def rows_products_margin(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.top_products_by_margin(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/products_margin.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )


# ── Brands tab ─────────────────────────────────────────────────────────────────

@router.get("/dashboard/tab/brands", response_class=HTMLResponse)
async def tab_brands(
    request: Request,
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    by_profit, total_profit = queries.top_brands_by_profit(db, page_size=page_size)
    by_margin, total_margin = queries.top_brands_by_margin(db, page_size=page_size)
    return templates.TemplateResponse(
        "partials/tab_brands.html",
        {
            "request": request,
            "by_profit": by_profit,
            "by_margin": by_margin,
            "loader_profit": make_loader(1, page_size, total_profit),
            "loader_margin": make_loader(1, page_size, total_margin),
            "page_size": page_size,
        },
    )


@router.get("/dashboard/tab/brands/rows/profit", response_class=HTMLResponse)
async def rows_brands_profit(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.top_brands_by_profit(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/brands_profit.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )


@router.get("/dashboard/tab/brands/rows/margin", response_class=HTMLResponse)
async def rows_brands_margin(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.top_brands_by_margin(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/brands_margin.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )


# ── Losers tab ─────────────────────────────────────────────────────────────────

@router.get("/dashboard/tab/losers", response_class=HTMLResponse)
async def tab_losers(
    request: Request,
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    losing_prods, total_prods = queries.losing_products(db, page_size=page_size)
    losing_brnds, total_brnds = queries.losing_brands(db, page_size=page_size)
    return templates.TemplateResponse(
        "partials/tab_losers.html",
        {
            "request": request,
            "losing_products": losing_prods,
            "losing_brands": losing_brnds,
            "loader_products": make_loader(1, page_size, total_prods),
            "loader_brands": make_loader(1, page_size, total_brnds),
            "page_size": page_size,
        },
    )


@router.get("/dashboard/tab/losers/rows/products", response_class=HTMLResponse)
async def rows_losers_products(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.losing_products(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/losers_products.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )


@router.get("/dashboard/tab/losers/rows/brands", response_class=HTMLResponse)
async def rows_losers_brands(
    request: Request,
    page: int = Query(default=2, ge=2),
    page_size: int = Query(default=25, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_sqlite_db),
):
    rows, total = queries.losing_brands(db, page=page, page_size=page_size)
    return templates.TemplateResponse(
        "partials/rows/losers_brands.html",
        {"request": request, "rows": rows, "loader": make_loader(page, page_size, total)},
    )
