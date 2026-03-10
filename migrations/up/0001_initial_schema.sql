CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    brand          INTEGER NOT NULL,
    description    TEXT    NOT NULL,
    vendor_name    TEXT    NOT NULL,
    sales_quantity INTEGER NOT NULL,
    sales_dollars  REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sales_brand_desc
    ON sales (brand, description);

CREATE TABLE IF NOT EXISTS purchases (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    store          INTEGER NOT NULL,
    brand          INTEGER NOT NULL,
    description    TEXT    NOT NULL,
    size           TEXT,
    vendor_name    TEXT,
    purchase_price REAL    NOT NULL,
    quantity       INTEGER NOT NULL,
    dollars        REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_purchases_brand_desc
    ON purchases (brand, description);
