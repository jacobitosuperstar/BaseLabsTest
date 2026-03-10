# Distribution Portal

Analytics dashboard for a US liquor/spirits distributor. Ingests raw CSV data
from a PwC case study, computes product and brand profitability, and presents
it through a paginated web dashboard with JWT authentication.

---

## Stack

| Layer | Technology |
|---|---|
| Web framework | FastAPI + Jinja2 templates |
| Frontend | Bootstrap 5.3.8 + HTMX 2.0.4 |
| Database | SQLite (WAL mode) |
| Analytics | DuckDB (ingestion) + sqlite3 (dashboard queries via `products_agg`) |
| Auth | JWT stored in httpOnly cookie |
| Config | `config.toml` via stdlib `tomllib` |
| Python | 3.12+ |
| Package manager | uv |

---

## Project Structure

```
.
├── auth/
│   ├── jwt_authentication.py   # token creation and decoding
│   └── views.py                # /auth/login and /auth/logout routes
├── dashboard/
│   ├── queries_agg.py          # sqlite3 queries against products_agg
│   └── views.py                # dashboard routes + HTMX tab/row endpoints
├── migrations/
│   ├── up/
│   │   ├── 0001_initial_schema.sql
│   │   └── 0002_products_agg.sql
│   └── down/
│       ├── 0001_initial_schema.sql
│       └── 0002_products_agg.sql
├── sales/
│   └── views.py                # /sales/new — record a sale + incremental aggregate update
├── pipeline/
│   ├── pre_checks.py           # require_login check
│   ├── wrappers.py             # log_requests wrapper
│   └── setup.py                # config-driven pipeline wired after route registration
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   └── partials/
│       ├── tab_products.html
│       ├── tab_brands.html
│       ├── tab_losers.html
│       └── rows/               # HTMX "load more" row partials (one per table)
├── config.toml                 # single source of truth for all settings
├── database.py                 # sqlite3 connection factory
├── db_populate.py              # CSV ingestion script
├── main.py                     # FastAPI app factory
├── migrations.py               # migration runner (up / rollback)
├── router.py                   # aggregates all routers
├── settings.py                 # typed settings loaded from config.toml
└── templates_config.py         # Jinja2 environment with currency/percent filters
```

---

## Database Schema

| Table | Description |
|---|---|
| `users` | Hashed credentials. Passwords hashed with bcrypt. |
| `sales` | ~12.8M rows from `SalesFINAL12312016.csv`. Columns: `brand`, `description`, `vendor_name`, `sales_quantity`, `sales_dollars`. |
| `purchases` | ~2.4M rows from `PurchasesFINAL12312016.csv`. Columns: `store`, `brand`, `description`, `size`, `vendor_name`, `purchase_price`, `quantity`, `dollars`. |
| `products_agg` | Pre-computed per-product aggregates. Columns: `brand`, `description`, `vendor_name`, `total_quantity`, `total_revenue`, `purchase_dollars`, `purchase_quantity`, `total_cost`, `total_profit`, `margin_pct`. |

---

## Profit Formula

```
unit_cost = SUM(purchase dollars) / SUM(purchase quantity)   -- per (brand, description)
profit    = sales_dollars − (sales_quantity × unit_cost)
margin    = profit / sales_dollars × 100
```

Pre-computed at ingestion time by DuckDB into `products_agg`. Dashboard queries read directly from that table via sqlite3.

---

## Ingestion

```bash
uv run python db_populate.py --create-user annie changeme
```

Each run: rolls back all migrations → re-applies → streams CSVs → pre-computes `products_agg` → creates user.

### CSV files loaded

| File | Table | Rows |
|---|---|---|
| `SalesFINAL12312016.csv` | `sales` | ~12.8M |
| `PurchasesFINAL12312016.csv` | `purchases` | ~2.4M |

### CSV files ignored

| File | Reason |
|---|---|
| `BegInvFINAL12312016.csv` | Retail price, not cost — unusable for COGS. |
| `EndInvFINAL12312016.csv` | Same. |
| `2017PurchasePricesDec.csv` | Wrong year. |
| `InvoicePurchases12312016.csv` | Vendor-level totals only, no product breakdown. |

---

## Migrations

```bash
uv run python migrations.py              # apply all pending
uv run python migrations.py --rollback   # roll back latest
```

SQL in `migrations/up/` and `migrations/down/`. Applied versions tracked in `_migrations` table.

---

## Running

```bash
make install           # install dependencies
make populate          # load data (default user: annie / changeme)
make run               # start at http://localhost:8000
```

---

## Architecture

### Request lifecycle

```
Browser
  │
  ▼
FastAPI route
  ├─ Pre-check: require_login   → reads JWT cookie → decode_token()
  ├─ Wrapper:   log_requests    → logs duration and status
  ▼
Endpoint
  ├─ get_sqlite_db()  → sqlite3 (dashboard queries against products_agg, auth, sales CRUD)
  ▼
Template response (Jinja2 + HTMX)
```

### Pipeline

Configured from `config.toml`, applied once at startup after all routes are registered:

```toml
[pipeline]
wrappers           = ["log_requests"]
global_pre_checks  = ["require_login"]
excluded_paths     = ["/auth/login", "/auth/logout", ...]
```

`setup_pipeline()` iterates every `APIRoute`, skips excluded paths, then:
1. Composes all pre-checks to run before the original endpoint.
2. Wraps the composed function with each wrapper.
3. Replaces `route.endpoint` and `route.dependant.call` with the wrapped
   version (`functools.wraps` preserves the original signature for
   FastAPI dependency resolution).

To add a new pre-check or wrapper: add a function to
`PRE_CHECKS` / `WRAPPERS` and name it in `config.toml`. No route changes needed.

For a detailed walkthrough: [I Got 99 Problems but Endpoint Configuration Ain't One](https://www.jacobobedoya.com/en/posts/config_driven_endpoint_pipelines/)

### `require_login` pre-check

Extracts the `Request` from resolved kwargs → reads `access_token` cookie →
calls `decode_token()` (raises 401 on invalid or expired token). The global
exception handler in `main.py` converts 401s to a redirect to `/auth/login`.

### `log_requests` wrapper

Wraps the full endpoint in try/except:
- **Success** → `INFO: <name> completed in Xs`
- **HTTPException** → `WARNING: <name> failed with <status> in Xs`, re-raises
- **Unhandled** → `ERROR: <name> error: <msg> in Xs`, converts to HTTP 500

Logs to the `"portal"` logger. Level is `DEBUG` when `debug = true` in
`config.toml`, otherwise `INFO`.

### Authentication flow

```
POST /auth/login
  ├─ lookup user → bcrypt.checkpw()
  ├─ success → create_token(sub=username) → set httpOnly cookie → redirect /
  └─ failure → re-render login.html with error banner (401)

GET /auth/logout
  └─ delete cookie → redirect /auth/login
```

Tokens signed with HS256. Cookie is `httpOnly` and `samesite=lax`.

---

## Trade-offs and Optimizations

### Pre-aggregated table

`products_agg` is populated at ingestion time by DuckDB, computing
`unit_cost = SUM(dollars) / SUM(quantity)` per product across all purchase
transactions. Dashboard queries read directly from this table via sqlite3 — no
DuckDB join per request.

COGS (`beginning inventory + purchases − ending inventory`) was the first
approach but abandoned: the inventory `Price` column is retail, not purchase
cost, and many products had no record in one or both snapshots. Missing
snapshots make COGS undefined; treating them as zero produced negative COGS and
margins above 5 000%. Purchase transaction history is the only cost signal
consistent across all products.

### Incremental aggregate updates

`products_agg` stores `purchase_dollars` and `purchase_quantity` alongside the
derived metrics. When a new sale arrives, the aggregate updates in O(1) without
rescanning any historical data:

```sql
UPDATE products_agg
SET total_quantity = total_quantity + :sq,
    total_revenue  = total_revenue  + :sd,
    total_cost     = ROUND((total_quantity + :sq) * (purchase_dollars / purchase_quantity), 2),
    total_profit   = ROUND((total_revenue  + :sd) - (total_quantity + :sq) * (purchase_dollars / purchase_quantity), 2),
    margin_pct     = ROUND(
        ((total_revenue + :sd) - (total_quantity + :sq) * (purchase_dollars / purchase_quantity))
        / NULLIF(total_revenue + :sd, 0) * 100, 2)
WHERE id = :id;
```

`unit_cost = purchase_dollars / purchase_quantity` is fixed at ingestion time.
Every derived column is a pure function of the stored raw sums and is updated
in the same statement. Purchase history is treated as a stable reference —
re-run `db_populate.py` if it changes.

### Memory

Dashboard requests use plain sqlite3 connections — opened per request, closed 
on response, no persistent state. DuckDB is only used during ingestion. SQLite 
in WAL mode allows concurrent readers and writers without blocking each other.

### Ingestion pipeline

```
DuckDB (main thread)              queue (maxsize=20)      SQLite writer thread
────────────────────              ──────────────────      ────────────────────
read_csv_auto() + fetchmany() →   put(batch)          →   executemany() + COMMIT
```

DuckDB outpaces SQLite writes and blocks on `queue.put()` when the queue is
full — the bounded queue is the back-pressure valve capping memory to ~1M rows
(~80 MB) at any time. Batches of 50 000 rows amortise SQLite's per-commit WAL
flush cost; fewer large transactions are faster than many small ones.
