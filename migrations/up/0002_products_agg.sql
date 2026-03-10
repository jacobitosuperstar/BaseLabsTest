CREATE TABLE IF NOT EXISTS products_agg (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    brand            INTEGER NOT NULL,
    description      TEXT    NOT NULL,
    vendor_name      TEXT    NOT NULL,
    total_quantity   INTEGER NOT NULL,
    total_revenue    REAL    NOT NULL,
    purchase_dollars REAL    NOT NULL,
    purchase_quantity INTEGER NOT NULL,
    total_cost       REAL    NOT NULL,
    total_profit     REAL    NOT NULL,
    margin_pct       REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_agg_profit ON products_agg (total_profit DESC);
CREATE INDEX IF NOT EXISTS idx_products_agg_margin ON products_agg (margin_pct DESC);
CREATE INDEX IF NOT EXISTS idx_products_agg_vendor ON products_agg (vendor_name);
