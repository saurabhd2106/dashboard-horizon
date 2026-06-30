"""Datasets (Postgres views/tables) registered in Superset.

These are created by load_data.py (sql/views.sql) and exposed to Superset as
physical datasets. Charts reference them by name.
"""

DATASETS = [
    # Executive
    "v_exec_kpis",
    "v_monthly_revenue_vs_target",
    "v_branch_contribution",
    "v_category_sales",
    "v_top_products",
    # Sales
    "v_route_performance",
    "v_salesperson_achievement",
    "v_customer_sales",
    "v_sales_enriched",
    "v_otif_overall",
    "v_otif_by_route",
    # Inventory
    "v_inventory_current",
    "v_below_reorder",
    "v_inventory_by_location",
    "v_inventory_by_category",
    "v_inventory_aging",
    "v_stock_movements_enriched",
    # Debtors
    "v_debtor_aging_latest",
    "v_debtor_aging_buckets",
    "v_credit_exposure",
    "v_receivables_trend",
    # Finance
    "v_gross_margin_monthly",
    "v_gross_profit_by_category",
    "v_bank_latest",
    "v_bank_trend",
    # Data quality / sync
    "v_sync_daily",
    "v_sync_recent",
    "v_sync_health",
    "v_data_quality",
]
