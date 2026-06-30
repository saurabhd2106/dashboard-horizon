"""Declarative definitions of the six Horizon dashboards.

``build(ds)`` takes a mapping of dataset-name -> dataset-id and returns a list
of dashboard specs. Each dashboard is a title + ordered rows of cells, where a
cell carries a ready-to-create chart payload plus its grid width/height.
The provisioner turns the rows into Superset ``position_json``.
"""

from __future__ import annotations

from typing import Callable, Dict, List

from . import charts as c

# Map dashboard title -> the short access name used in dataset/superset_users.csv
DASHBOARD_ACCESS_NAME = {
    "Executive Dashboard": "Executive",
    "Sales Analytics": "Sales",
    "Inventory": "Inventory",
    "Debtors": "Debtors",
    "Finance": "Finance",
    "Data Quality & Sync Monitor": "Data Quality",
}


def _cell(payload: dict, w: int, h: int = 50) -> dict:
    return {"payload": payload, "w": w, "h": h}


def build(ds: Dict[str, int]) -> List[dict]:
    def d(name: str) -> int:
        if name not in ds:
            raise KeyError(f"dataset id missing for {name}")
        return ds[name]

    dashboards: List[dict] = []

    # ===================== EXECUTIVE =====================================
    exec_rows = [
        [
            _cell(c.big_number("Revenue This Month", d("v_exec_kpis"),
                               c.metric_sql("MAX(revenue_this_month)", "Revenue this month"),
                               subheader="June 2025 net sales (MWK)", number_format=c.MWK), 3, 50),
            _cell(c.gauge("% of Target", d("v_exec_kpis"),
                          c.metric_sql("MAX(achievement_pct)", "% of target"),
                          min_val=0, max_val=150, intervals="80,100,150"), 3, 50),
            _cell(c.gauge("Gross Margin", d("v_exec_kpis"),
                          c.metric_sql("MAX(gross_margin_pct)", "Gross margin %"),
                          min_val=0, max_val=100, intervals="20,35,100"), 3, 50),
            _cell(c.big_number("Cash Position", d("v_exec_kpis"),
                               c.metric_sql("MAX(cash_position_mwk)", "Cash position"),
                               subheader="across 4 accounts (MWK)", number_format=c.MWK), 3, 50),
        ],
        [
            _cell(c.big_number("Total Receivables", d("v_exec_kpis"),
                               c.metric_sql("MAX(total_receivables_mwk)", "Total receivables"),
                               subheader="owed by customers (MWK)", number_format=c.MWK), 3, 50),
            _cell(c.big_number("90+ Days Overdue", d("v_exec_kpis"),
                               c.metric_sql("MAX(receivables_90plus_mwk)", "90+ days overdue"),
                               subheader="cash at risk (MWK)", number_format=c.MWK), 3, 50),
            _cell(c.pie("Branch Contribution", d("v_branch_contribution"),
                        "branch", c.metric_simple("net_sales_mwk", "SUM", "Net sales")), 6, 50),
        ],
        [
            _cell(c.timeseries_bar("Monthly Revenue vs Target", d("v_monthly_revenue_vs_target"),
                                   "sales_month",
                                   [c.metric_simple("net_sales_mwk", "SUM", "Net sales"),
                                    c.metric_simple("target_mwk", "SUM", "Target")]), 12, 55),
        ],
        [
            _cell(c.bar("Revenue by Category", d("v_category_sales"),
                        "category", [c.metric_simple("net_sales_mwk", "SUM", "Net sales")]), 6, 50),
            _cell(c.bar("Top 10 Products", d("v_top_products"),
                        "product_name", [c.metric_simple("net_sales_mwk", "SUM", "Net sales")],
                        row_limit=10), 6, 50),
        ],
    ]
    dashboards.append({
        "title": "Executive Dashboard",
        "slug": "executive",
        "description": "The whole business at a glance - revenue, margin, cash, debtors and branch split.",
        "rows": exec_rows,
        "filters": [
            {"name": "Branch", "dataset": "v_branch_contribution", "column": "branch", "type": "filter_select"},
            {"name": "Category", "dataset": "v_category_sales", "column": "category", "type": "filter_select"},
            {"name": "Net sales range", "dataset": "v_branch_contribution", "column": "net_sales_mwk", "type": "filter_range"},
        ],
    })

    # ===================== SALES ANALYTICS ===============================
    sales_rows = [
        [
            _cell(c.bar("Sales by Branch", d("v_branch_contribution"),
                        "branch", [c.metric_simple("net_sales_mwk", "SUM", "Net sales")]), 4, 50),
            _cell(c.bar("Sales by Route", d("v_route_performance"),
                        "route_code", [c.metric_simple("net_sales_mwk", "SUM", "Net sales")]), 4, 50),
            _cell(c.pie("Sales by Category", d("v_category_sales"),
                        "category", c.metric_simple("net_sales_mwk", "SUM", "Net sales")), 4, 50),
        ],
        [
            _cell(c.gauge("Avg Route Achievement vs Target", d("v_route_performance"),
                          c.metric_simple("achievement_pct", "AVG", "Achievement %"),
                          min_val=0, max_val=150, intervals="80,100,150"), 6, 55),
            _cell(c.bar("Top 10 Products", d("v_top_products"),
                        "product_name", [c.metric_simple("net_sales_mwk", "SUM", "Net sales")],
                        row_limit=10), 6, 55),
        ],
        [
            _cell(c.timeseries_line("Monthly Sales Trend + Forecast", d("v_monthly_revenue_vs_target"),
                                    "sales_month",
                                    [c.metric_simple("net_sales_mwk", "SUM", "Net sales")],
                                    forecast=True), 12, 55),
        ],
        [
            _cell(c.table("Salesperson Achievement", d("v_salesperson_achievement"),
                          ["salesperson", "branch", "net_sales_mwk", "target_mwk", "achievement_pct"],
                          order_by="net_sales_mwk"), 6, 55),
            _cell(c.table("Sales by Customer", d("v_customer_sales"),
                          ["customer_name", "branch", "route_code", "net_sales_mwk", "line_items"],
                          order_by="net_sales_mwk"), 6, 55),
        ],
        [
            _cell(c.gauge("OTIF", d("v_otif_overall"),
                          c.metric_sql("MAX(otif_pct)", "OTIF %"),
                          min_val=0, max_val=100, intervals="75,90,100"), 3, 50),
            _cell(c.gauge("On-Time", d("v_otif_overall"),
                          c.metric_sql("MAX(on_time_pct)", "On-time %"),
                          min_val=0, max_val=100, intervals="80,90,100"), 3, 50),
            _cell(c.gauge("In-Full", d("v_otif_overall"),
                          c.metric_sql("MAX(in_full_pct)", "In-full %"),
                          min_val=0, max_val=100, intervals="85,95,100"), 3, 50),
            _cell(c.bar("OTIF by Route", d("v_otif_by_route"),
                        "route_code", [c.metric_simple("otif_pct", "AVG", "OTIF %")],
                        order_desc=False, number_format=".0f"), 3, 50),
        ],
    ]
    dashboards.append({
        "title": "Sales Analytics",
        "slug": "sales",
        "description": "Sales by branch, route, product, customer and salesperson, with forecast and OTIF.",
        "rows": sales_rows,
        "filters": [
            {"name": "Branch", "dataset": "v_sales_enriched", "column": "branch", "type": "filter_select"},
            {"name": "Category", "dataset": "v_sales_enriched", "column": "category", "type": "filter_select"},
            {"name": "Date range", "dataset": "v_sales_enriched", "column": "voucher_date", "type": "filter_time"},
            {"name": "Route", "dataset": "v_route_performance", "column": "route_code", "type": "filter_select"},
            {"name": "Salesperson", "dataset": "v_salesperson_achievement", "column": "salesperson", "type": "filter_select"},
            {"name": "Achievement % range", "dataset": "v_route_performance", "column": "achievement_pct", "type": "filter_range"},
        ],
    })

    # ===================== INVENTORY =====================================
    reorder_cf = [c.cf_greater("shortfall", 0)]
    inv_rows = [
        [
            _cell(c.big_number("Total Stock Value", d("v_inventory_current"),
                               c.metric_simple("stock_value_mwk", "SUM", "Stock value"),
                               subheader="across 7 locations (MWK)", number_format=c.MWK), 4, 50),
            _cell(c.big_number("SKUs Below Reorder", d("v_below_reorder"),
                               c.metric_sql("COUNT(*)", "SKUs below reorder"),
                               subheader="items need reordering", number_format=".0f"), 4, 50),
            _cell(c.pie("Stock Value by Category", d("v_inventory_by_category"),
                        "category", c.metric_simple("stock_value_mwk", "SUM", "Stock value")), 4, 50),
        ],
        [
            _cell(c.table("Reorder Alerts", d("v_below_reorder"),
                          ["branch", "godown_name", "product_name", "quantity_on_hand",
                           "reorder_level", "shortfall", "stock_value_mwk"],
                          order_by="shortfall", conditional_formatting=reorder_cf), 12, 50),
        ],
        [
            _cell(c.bar("Stock by Location", d("v_inventory_by_location"),
                        "godown_name", [c.metric_simple("stock_value_mwk", "SUM", "Stock value")]), 6, 50),
            _cell(c.bar("Inventory Aging", d("v_inventory_aging"),
                        "age_bucket", [c.metric_simple("stock_value_mwk", "SUM", "Stock value")],
                        order_desc=False), 6, 50),
        ],
        [
            _cell(c.table("Stock Movements", d("v_stock_movements_enriched"),
                          ["movement_date", "movement_type", "from_godown", "to_godown",
                           "product_name", "quantity", "reference"],
                          order_by="movement_date"), 12, 50),
        ],
    ]
    dashboards.append({
        "title": "Inventory",
        "slug": "inventory",
        "description": "Stock levels, reorder alerts, aging and movement across warehouses and vans.",
        "rows": inv_rows,
        "filters": [
            {"name": "Branch", "dataset": "v_inventory_current", "column": "branch", "type": "filter_select"},
            {"name": "Category", "dataset": "v_inventory_current", "column": "category", "type": "filter_select"},
            {"name": "Location", "dataset": "v_inventory_by_location", "column": "godown_name", "type": "filter_select"},
            {"name": "Godown type", "dataset": "v_inventory_by_location", "column": "godown_type", "type": "filter_select"},
            {"name": "Days in stock range", "dataset": "v_inventory_current", "column": "days_in_stock", "type": "filter_range"},
            {"name": "Stock value range", "dataset": "v_inventory_by_category", "column": "stock_value_mwk", "type": "filter_range"},
        ],
    })

    # ===================== DEBTORS =======================================
    exposure_cf = [c.cf_greater("exposure_pct", 90)]
    debt_rows = [
        [
            _cell(c.big_number("Total Receivables", d("v_debtor_aging_latest"),
                               c.metric_simple("total_outstanding", "SUM", "Total receivables"),
                               subheader="owed by customers (MWK)", number_format=c.MWK), 3, 50),
            _cell(c.big_number("90+ Days Overdue", d("v_debtor_aging_latest"),
                               c.metric_simple("days_90plus_mwk", "SUM", "90+ overdue"),
                               subheader="cash at risk (MWK)", number_format=c.MWK), 3, 50),
            _cell(c.pie("Debtors by Branch", d("v_debtor_aging_latest"),
                        "branch", c.metric_simple("total_outstanding", "SUM", "Receivables")), 6, 50),
        ],
        [
            _cell(c.bar("Receivables Aging", d("v_debtor_aging_buckets"),
                        "bucket", [c.metric_simple("amount_mwk", "SUM", "Amount")],
                        order_desc=False), 6, 50),
            _cell(c.bar("Top Overdue Customers", d("v_debtor_aging_latest"),
                        "customer_name", [c.metric_simple("overdue_mwk", "SUM", "Overdue")],
                        row_limit=10), 6, 50),
        ],
        [
            _cell(c.table("Credit Exposure vs Limit", d("v_credit_exposure"),
                          ["customer_name", "branch", "credit_limit", "total_outstanding",
                           "exposure_pct", "days_90plus_mwk"],
                          order_by="exposure_pct", conditional_formatting=exposure_cf), 12, 50),
        ],
        [
            _cell(c.timeseries_line("Receivables Trend + Collection Forecast", d("v_receivables_trend"),
                                    "balance_date",
                                    [c.metric_simple("total_outstanding", "SUM", "Total receivables")],
                                    forecast=True), 12, 55),
        ],
    ]
    dashboards.append({
        "title": "Debtors",
        "slug": "debtors",
        "description": "Who owes you, how overdue, and the cash at risk - with credit exposure and forecast.",
        "rows": debt_rows,
        "filters": [
            {"name": "Branch", "dataset": "v_debtor_aging_latest", "column": "branch", "type": "filter_select"},
            {"name": "Route", "dataset": "v_debtor_aging_latest", "column": "route_code", "type": "filter_select"},
            {"name": "Customer", "dataset": "v_debtor_aging_latest", "column": "customer_name", "type": "filter_select"},
            {"name": "Credit exposure % range", "dataset": "v_credit_exposure", "column": "exposure_pct", "type": "filter_range"},
            {"name": "Outstanding range", "dataset": "v_debtor_aging_latest", "column": "total_outstanding", "type": "filter_range"},
        ],
    })

    # ===================== FINANCE =======================================
    fin_rows = [
        [
            _cell(c.big_number("Cash Position", d("v_bank_latest"),
                               c.metric_simple("balance_mwk", "SUM", "Cash position"),
                               subheader="across 4 accounts (MWK)", number_format=c.MWK), 4, 50),
            _cell(c.gauge("Gross Margin", d("v_exec_kpis"),
                          c.metric_sql("MAX(gross_margin_pct)", "Gross margin %"),
                          min_val=0, max_val=100, intervals="20,35,100"), 4, 50),
            _cell(c.bar("Balances by Account", d("v_bank_latest"),
                        "account_name", [c.metric_simple("balance_mwk", "SUM", "Balance")]), 4, 50),
        ],
        [
            _cell(c.timeseries_line("Bank Balance Trend", d("v_bank_trend"),
                                    "balance_date",
                                    [c.metric_simple("balance_mwk", "SUM", "Balance")],
                                    series="account_name"), 12, 55),
        ],
        [
            _cell(c.timeseries_bar("Revenue vs COGS", d("v_gross_margin_monthly"),
                                   "sales_month",
                                   [c.metric_simple("net_sales_mwk", "SUM", "Net sales"),
                                    c.metric_simple("cogs_mwk", "SUM", "COGS")]), 6, 55),
            _cell(c.timeseries_line("Gross Margin Trend", d("v_gross_margin_monthly"),
                                    "sales_month",
                                    [c.metric_simple("gross_margin_pct", "MAX", "Gross margin %")],
                                    number_format=".1f"), 6, 55),
        ],
        [
            _cell(c.bar("Gross Profit by Category", d("v_gross_profit_by_category"),
                        "category", [c.metric_simple("gross_profit_mwk", "SUM", "Gross profit")]), 12, 50),
        ],
    ]
    dashboards.append({
        "title": "Finance",
        "slug": "finance",
        "description": "Cash position, bank balances, gross margin and profitability over time.",
        "rows": fin_rows,
        "filters": [
            {"name": "Account", "dataset": "v_bank_latest", "column": "account_name", "type": "filter_select"},
            {"name": "Category", "dataset": "v_gross_profit_by_category", "column": "category", "type": "filter_select"},
            {"name": "Date range", "dataset": "v_bank_trend", "column": "balance_date", "type": "filter_time"},
        ],
    })

    # ===================== DATA QUALITY & SYNC ===========================
    dq_rows = [
        [
            _cell(c.big_number("Total Sync Runs", d("v_sync_health"),
                               c.metric_sql("MAX(total_runs)", "Total sync runs"),
                               subheader="Tally syncs to date", number_format=".0f"), 3, 50),
            _cell(c.big_number("Records Pulled", d("v_sync_health"),
                               c.metric_sql("MAX(total_records_pulled)", "Records pulled"),
                               subheader="total records synced", number_format=c.SMART), 3, 50),
            _cell(c.big_number("Anomalies Flagged", d("v_sync_health"),
                               c.metric_sql("MAX(total_anomalies)", "Anomalies flagged"),
                               subheader="caught by the sync monitor", number_format=".0f"), 3, 50),
            _cell(c.gauge("Sync Success Rate", d("v_sync_health"),
                          c.metric_sql("MAX(success_rate_pct)", "Success rate %"),
                          min_val=0, max_val=100, intervals="90,98,100"), 3, 50),
        ],
        [
            _cell(c.timeseries_line("Sync Activity Over Time", d("v_sync_daily"),
                                    "sync_day",
                                    [c.metric_simple("records_pulled", "SUM", "Records pulled"),
                                     c.metric_simple("anomalies_flagged", "SUM", "Anomalies")],
                                    time_grain="P1D", number_format=c.SMART), 12, 55),
        ],
        [
            _cell(c.table("Recent Sync Log", d("v_sync_recent"),
                          ["synced_at", "records_pulled", "records_inserted", "records_updated",
                           "anomalies_flagged", "sync_status", "notes"],
                          order_by="synced_at"), 12, 50),
        ],
        [
            _cell(c.table("Data Quality Flags", d("v_data_quality"),
                          ["detected_at", "flag_type", "source_value", "canonical_value",
                           "resolution", "resolved"],
                          order_by="detected_at"), 12, 45),
        ],
    ]
    dashboards.append({
        "title": "Data Quality & Sync Monitor",
        "slug": "data-quality",
        "description": "Health of the Tally sync and the data-quality flags it raises.",
        "rows": dq_rows,
        "filters": [
            {"name": "Sync status", "dataset": "v_sync_recent", "column": "sync_status", "type": "filter_select"},
            {"name": "Flag type", "dataset": "v_data_quality", "column": "flag_type", "type": "filter_select"},
            {"name": "Resolved", "dataset": "v_data_quality", "column": "resolved", "type": "filter_select"},
            {"name": "Date range", "dataset": "v_sync_recent", "column": "synced_at", "type": "filter_time"},
        ],
    })

    return dashboards
