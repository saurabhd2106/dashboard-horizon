-- =============================================================================
-- Horizon Global - analytical views
-- Recreated by load_data.py after the raw CSV tables are (re)loaded.
-- All business logic (margins, aging, achievement, current stock) lives here so
-- the Superset charts stay simple and the numbers match the demo specification.
-- =============================================================================

-- --- SALES -------------------------------------------------------------------

CREATE OR REPLACE VIEW v_sales_enriched AS
SELECT
    voucher_id,
    voucher_date,
    date_trunc('month', voucher_date)::date AS sales_month,
    branch,
    route_code,
    salesperson,
    customer_code,
    customer_name,
    sku_code,
    product_name,
    category,
    quantity,
    unit_price_mwk,
    gross_amount_mwk,
    discount_mwk,
    net_amount_mwk,
    cogs_mwk,
    (net_amount_mwk - cogs_mwk) AS gross_profit_mwk,
    payment_terms_days
FROM sales_vouchers;

-- Monthly net sales vs aggregated route targets (for the revenue-vs-target chart).
CREATE OR REPLACE VIEW v_monthly_revenue_vs_target AS
SELECT
    m.sales_month,
    m.net_sales_mwk,
    t.target_mwk,
    ROUND(100.0 * m.net_sales_mwk / NULLIF(t.target_mwk, 0), 1) AS achievement_pct
FROM (
    SELECT sales_month, SUM(net_amount_mwk) AS net_sales_mwk
    FROM v_sales_enriched
    GROUP BY sales_month
) m
LEFT JOIN (
    SELECT target_month::date AS sales_month, SUM(target_mwk) AS target_mwk
    FROM sales_targets
    GROUP BY target_month::date
) t ON m.sales_month = t.sales_month;

CREATE OR REPLACE VIEW v_branch_contribution AS
SELECT branch, SUM(net_amount_mwk) AS net_sales_mwk
FROM v_sales_enriched
GROUP BY branch;

CREATE OR REPLACE VIEW v_route_performance AS
SELECT
    r.branch,
    r.route_code,
    r.salesperson,
    r.net_sales_mwk,
    t.target_mwk,
    ROUND(100.0 * r.net_sales_mwk / NULLIF(t.target_mwk, 0), 1) AS achievement_pct
FROM (
    SELECT branch, route_code, salesperson, SUM(net_amount_mwk) AS net_sales_mwk
    FROM v_sales_enriched
    GROUP BY branch, route_code, salesperson
) r
LEFT JOIN (
    SELECT route_code, SUM(target_mwk) AS target_mwk
    FROM sales_targets
    GROUP BY route_code
) t ON r.route_code = t.route_code;

CREATE OR REPLACE VIEW v_salesperson_achievement AS
SELECT
    s.salesperson,
    s.branch,
    s.net_sales_mwk,
    t.target_mwk,
    ROUND(100.0 * s.net_sales_mwk / NULLIF(t.target_mwk, 0), 1) AS achievement_pct
FROM (
    SELECT salesperson, branch, SUM(net_amount_mwk) AS net_sales_mwk
    FROM v_sales_enriched
    GROUP BY salesperson, branch
) s
LEFT JOIN (
    SELECT salesperson, SUM(target_mwk) AS target_mwk
    FROM sales_targets
    GROUP BY salesperson
) t ON s.salesperson = t.salesperson;

CREATE OR REPLACE VIEW v_top_products AS
SELECT
    product_name,
    category,
    SUM(net_amount_mwk) AS net_sales_mwk,
    SUM(quantity)       AS quantity,
    SUM(gross_profit_mwk) AS gross_profit_mwk
FROM v_sales_enriched
GROUP BY product_name, category;

CREATE OR REPLACE VIEW v_category_sales AS
SELECT
    category,
    branch,
    SUM(net_amount_mwk) AS net_sales_mwk,
    SUM(quantity)       AS quantity
FROM v_sales_enriched
GROUP BY category, branch;

CREATE OR REPLACE VIEW v_customer_sales AS
SELECT
    customer_code,
    customer_name,
    branch,
    route_code,
    SUM(net_amount_mwk) AS net_sales_mwk,
    COUNT(*)            AS line_items
FROM v_sales_enriched
GROUP BY customer_code, customer_name, branch, route_code;

-- --- GROSS MARGIN / FINANCE --------------------------------------------------

CREATE OR REPLACE VIEW v_gross_margin_monthly AS
SELECT
    sales_month,
    SUM(net_amount_mwk)                  AS net_sales_mwk,
    SUM(cogs_mwk)                        AS cogs_mwk,
    SUM(gross_profit_mwk)                AS gross_profit_mwk,
    ROUND(100.0 * SUM(gross_profit_mwk) / NULLIF(SUM(net_amount_mwk), 0), 1) AS gross_margin_pct
FROM v_sales_enriched
GROUP BY sales_month;

CREATE OR REPLACE VIEW v_gross_profit_by_category AS
SELECT
    category,
    SUM(net_amount_mwk)   AS net_sales_mwk,
    SUM(gross_profit_mwk) AS gross_profit_mwk,
    ROUND(100.0 * SUM(gross_profit_mwk) / NULLIF(SUM(net_amount_mwk), 0), 1) AS gross_margin_pct
FROM v_sales_enriched
GROUP BY category;

-- Latest balance per bank/cash account.
CREATE OR REPLACE VIEW v_bank_latest AS
SELECT bb.account_name, bb.balance_date, bb.balance_mwk
FROM bank_balances bb
JOIN (
    SELECT account_name, MAX(balance_date) AS md
    FROM bank_balances
    GROUP BY account_name
) m ON m.account_name = bb.account_name AND m.md = bb.balance_date;

-- Full balance history for the multi-account trend line.
CREATE OR REPLACE VIEW v_bank_trend AS
SELECT account_name, balance_date, balance_mwk
FROM bank_balances;

-- --- INVENTORY ---------------------------------------------------------------

CREATE OR REPLACE VIEW v_inventory_current AS
SELECT
    il.snapshot_date,
    il.godown_code,
    g.godown_name,
    g.branch,
    g.type AS godown_type,
    il.sku_code,
    il.product_name,
    s.category,
    il.quantity_on_hand,
    il.reorder_level,
    il.below_reorder,
    il.days_in_stock,
    il.stock_value_mwk
FROM inventory_levels il
LEFT JOIN godowns g ON g.godown_code = il.godown_code
LEFT JOIN skus s ON s.sku_code = il.sku_code
WHERE il.snapshot_date = (SELECT MAX(snapshot_date) FROM inventory_levels);

CREATE OR REPLACE VIEW v_below_reorder AS
SELECT
    branch,
    godown_code,
    godown_name,
    sku_code,
    product_name,
    category,
    quantity_on_hand,
    reorder_level,
    (reorder_level - quantity_on_hand) AS shortfall,
    days_in_stock,
    stock_value_mwk
FROM v_inventory_current
WHERE quantity_on_hand < reorder_level;

CREATE OR REPLACE VIEW v_inventory_by_location AS
SELECT
    branch,
    godown_code,
    godown_name,
    godown_type,
    SUM(quantity_on_hand) AS quantity_on_hand,
    SUM(stock_value_mwk)  AS stock_value_mwk
FROM v_inventory_current
GROUP BY branch, godown_code, godown_name, godown_type;

CREATE OR REPLACE VIEW v_inventory_by_category AS
SELECT
    category,
    SUM(quantity_on_hand) AS quantity_on_hand,
    SUM(stock_value_mwk)  AS stock_value_mwk
FROM v_inventory_current
GROUP BY category;

CREATE OR REPLACE VIEW v_inventory_aging AS
SELECT
    CASE
        WHEN days_in_stock <= 30 THEN '0-30 days'
        WHEN days_in_stock <= 60 THEN '31-60 days'
        WHEN days_in_stock <= 90 THEN '61-90 days'
        ELSE '90+ days'
    END AS age_bucket,
    CASE
        WHEN days_in_stock <= 30 THEN 1
        WHEN days_in_stock <= 60 THEN 2
        WHEN days_in_stock <= 90 THEN 3
        ELSE 4
    END AS bucket_order,
    SUM(stock_value_mwk)  AS stock_value_mwk,
    SUM(quantity_on_hand) AS quantity_on_hand,
    COUNT(*)              AS line_items
FROM v_inventory_current
GROUP BY 1, 2;

CREATE OR REPLACE VIEW v_stock_movements_enriched AS
SELECT
    sm.movement_id,
    sm.movement_date,
    sm.movement_type,
    sm.from_godown,
    sm.to_godown,
    sm.sku_code,
    sm.product_name,
    sm.quantity,
    sm.total_cost_mwk,
    sm.reference
FROM stock_movements sm;

-- --- DEBTORS -----------------------------------------------------------------

CREATE OR REPLACE VIEW v_debtor_aging_latest AS
SELECT
    db.customer_code,
    db.customer_name,
    db.balance_date,
    db.days_0_30_mwk,
    db.days_31_60_mwk,
    db.days_61_90_mwk,
    db.days_90plus_mwk,
    (db.days_31_60_mwk + db.days_61_90_mwk + db.days_90plus_mwk) AS overdue_mwk,
    db.total_outstanding,
    c.branch,
    c.route_code,
    c.credit_limit
FROM debtor_balances db
LEFT JOIN customers c ON c.customer_code = db.customer_code
WHERE db.balance_date = (SELECT MAX(balance_date) FROM debtor_balances);

-- Aging buckets unpivoted for the bar chart.
CREATE OR REPLACE VIEW v_debtor_aging_buckets AS
SELECT '0-30 days'  AS bucket, 1 AS bucket_order, SUM(days_0_30_mwk)   AS amount_mwk FROM v_debtor_aging_latest
UNION ALL
SELECT '31-60 days', 2, SUM(days_31_60_mwk)  FROM v_debtor_aging_latest
UNION ALL
SELECT '61-90 days', 3, SUM(days_61_90_mwk)  FROM v_debtor_aging_latest
UNION ALL
SELECT '90+ days',   4, SUM(days_90plus_mwk) FROM v_debtor_aging_latest;

CREATE OR REPLACE VIEW v_credit_exposure AS
SELECT
    customer_code,
    customer_name,
    branch,
    credit_limit,
    total_outstanding,
    days_90plus_mwk,
    ROUND(100.0 * total_outstanding / NULLIF(credit_limit, 0), 1) AS exposure_pct
FROM v_debtor_aging_latest;

-- Total receivables across all snapshots (trend + collection forecast input).
CREATE OR REPLACE VIEW v_receivables_trend AS
SELECT
    balance_date,
    SUM(total_outstanding)  AS total_outstanding,
    SUM(days_90plus_mwk)    AS days_90plus_mwk
FROM debtor_balances
GROUP BY balance_date;

-- --- SYNC MONITOR / DATA QUALITY --------------------------------------------

CREATE OR REPLACE VIEW v_sync_daily AS
SELECT
    date_trunc('day', synced_at)::date AS sync_day,
    COUNT(*)                  AS runs,
    SUM(records_pulled)       AS records_pulled,
    SUM(records_inserted)     AS records_inserted,
    SUM(records_updated)      AS records_updated,
    SUM(anomalies_flagged)    AS anomalies_flagged
FROM sync_log
GROUP BY 1;

CREATE OR REPLACE VIEW v_sync_recent AS
SELECT
    sync_id,
    synced_at,
    records_pulled,
    records_inserted,
    records_updated,
    anomalies_flagged,
    sync_status,
    notes
FROM sync_log
ORDER BY synced_at DESC
LIMIT 200;

CREATE OR REPLACE VIEW v_sync_health AS
SELECT
    (SELECT MAX(synced_at) FROM sync_log)        AS last_sync_at,
    (SELECT COUNT(*) FROM sync_log)              AS total_runs,
    (SELECT COALESCE(SUM(records_pulled), 0) FROM sync_log)   AS total_records_pulled,
    (SELECT COALESCE(SUM(anomalies_flagged), 0) FROM sync_log) AS total_anomalies,
    (SELECT ROUND(100.0 * SUM(CASE WHEN sync_status = 'success' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 1)
       FROM sync_log)                            AS success_rate_pct;

CREATE OR REPLACE VIEW v_data_quality AS
SELECT
    flag_id,
    detected_at,
    flag_type,
    source_value,
    canonical_value,
    voucher_id,
    resolution,
    resolved,
    CASE WHEN resolved = 'YES' THEN 1 ELSE 0 END AS is_resolved
FROM data_quality_flags;

-- --- EXECUTIVE KPI SUMMARY (single row) -------------------------------------
-- Powers the Big Number tiles on the Executive dashboard. "This month" is the
-- latest sales month present in the data (June 2025 in the demo dataset).

CREATE OR REPLACE VIEW v_exec_kpis AS
WITH cm AS (
    SELECT MAX(sales_month) AS m FROM v_sales_enriched
)
SELECT
    (SELECT SUM(net_amount_mwk) FROM v_sales_enriched WHERE sales_month = (SELECT m FROM cm)) AS revenue_this_month,
    (SELECT SUM(target_mwk) FROM sales_targets WHERE target_month::date = (SELECT m FROM cm)) AS target_this_month,
    ROUND(
        100.0 * (SELECT SUM(net_amount_mwk) FROM v_sales_enriched WHERE sales_month = (SELECT m FROM cm))
        / NULLIF((SELECT SUM(target_mwk) FROM sales_targets WHERE target_month::date = (SELECT m FROM cm)), 0)
    , 1) AS achievement_pct,
    (SELECT ROUND(100.0 * SUM(gross_profit_mwk) / NULLIF(SUM(net_amount_mwk), 0), 1) FROM v_sales_enriched) AS gross_margin_pct,
    (SELECT SUM(balance_mwk) FROM v_bank_latest) AS cash_position_mwk,
    (SELECT SUM(total_outstanding) FROM v_debtor_aging_latest) AS total_receivables_mwk,
    (SELECT SUM(days_90plus_mwk) FROM v_debtor_aging_latest) AS receivables_90plus_mwk,
    (SELECT ROUND(100.0 * SUM(CASE WHEN branch = 'Blantyre' THEN net_amount_mwk ELSE 0 END) / NULLIF(SUM(net_amount_mwk), 0), 1) FROM v_sales_enriched) AS blantyre_pct,
    (SELECT ROUND(100.0 * SUM(CASE WHEN branch = 'Lilongwe' THEN net_amount_mwk ELSE 0 END) / NULLIF(SUM(net_amount_mwk), 0), 1) FROM v_sales_enriched) AS lilongwe_pct;

-- --- OTIF / SERVICE (DERIVED / ILLUSTRATIVE) --------------------------------
-- NOTE: the source CSVs contain no delivery on-time / in-full data, so OTIF
-- cannot be computed from source. These two views reproduce the headline
-- service figures from the demo specification (overall OTIF 78%, on-time 85%,
-- in-full 91%, with route BLT-3 weakest) purely for the demonstration.

CREATE OR REPLACE VIEW v_otif_overall AS
SELECT
    78.0 AS otif_pct,
    85.0 AS on_time_pct,
    91.0 AS in_full_pct;

CREATE OR REPLACE VIEW v_otif_by_route AS
SELECT * FROM (
    VALUES
        ('BLT-1', 'Blantyre', 88.0, 90.0, 96.0),
        ('BLT-2', 'Blantyre', 84.0, 88.0, 94.0),
        ('BLT-3', 'Blantyre', 61.0, 74.0, 82.0),
        ('LLW-1', 'Lilongwe', 82.0, 87.0, 93.0),
        ('LLW-2', 'Lilongwe', 80.0, 86.0, 92.0)
) AS t(route_code, branch, otif_pct, on_time_pct, in_full_pct);
