"""Chart payload builders for the Superset REST API.

Each function returns a dict ready to POST/PUT to /api/v1/chart/. We populate
``params`` (the chart's form_data); Superset rebuilds the query_context from
form_data when a dashboard renders the chart, so it is not stored here.

Money is shown with a Malawi Kwacha prefix via the ``MWK`` number format.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

DATASOURCE_TYPE = "table"
SMART = "SMART_NUMBER"
# Superset uses d3-format, which has no literal-text prefix (so no "MWK ..." in
# the number itself). Kwacha values are large, so we use the compact SMART
# format (e.g. 506M); "MWK" appears in chart titles/subheaders instead.
MWK = SMART
PCT = ".1f"                   # 1 decimal, used with a % suffix in labels

# Shared chart palette (screenshot-aligned purple-centric scheme)
CHART_COLOR_SCHEME = "d3Category10"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def metric_simple(column: str, aggregate: str = "SUM", label: Optional[str] = None) -> dict:
    label = label or f"{aggregate}({column})"
    return {
        "expressionType": "SIMPLE",
        "column": {"column_name": column},
        "aggregate": aggregate,
        "label": label,
        "optionName": f"m_{_slug(label)}_{_slug(column)}",
    }


def metric_sql(expression: str, label: str) -> dict:
    return {
        "expressionType": "SQL",
        "sqlExpression": expression,
        "label": label,
        "optionName": f"m_{_slug(label)}",
    }


def _payload(name: str, viz_type: str, ds_id: int, params: dict) -> dict:
    full = {"datasource": f"{ds_id}__{DATASOURCE_TYPE}", "viz_type": viz_type}
    full.update(params)
    return {
        "slice_name": name,
        "viz_type": viz_type,
        "datasource_id": ds_id,
        "datasource_type": DATASOURCE_TYPE,
        "params": json.dumps(full),
    }


# --- builders ----------------------------------------------------------------

def big_number(name: str, ds_id: int, metric: dict, subheader: str = "",
               number_format: str = SMART) -> dict:
    params = {
        "metric": metric,
        "adhoc_filters": [],
        "subheader": subheader,
        "y_axis_format": number_format,
        "time_format": "smart_date",
        "header_font_size": 0.4,
        "subheader_font_size": 0.15,
        "time_range": "No filter",
    }
    return _payload(name, "big_number_total", ds_id, params)


def pie(name: str, ds_id: int, groupby: str, metric: dict,
        donut: bool = True) -> dict:
    params = {
        "groupby": [groupby],
        "metric": metric,
        "adhoc_filters": [],
        "row_limit": 100,
        "sort_by_metric": True,
        "show_legend": True,
        "label_type": "key_percent",
        "number_format": MWK,
        "donut": donut,
        "innerRadius": 50,
        "outerRadius": 80,
        "color_scheme": CHART_COLOR_SCHEME,
        "time_range": "No filter",
    }
    return _payload(name, "pie", ds_id, params)


def bar(name: str, ds_id: int, groupby: str, metrics: List[dict],
        row_limit: int = 50, order_desc: bool = True,
        number_format: str = MWK) -> dict:
    params = {
        "metrics": metrics,
        "groupby": [groupby],
        "columns": [],
        "adhoc_filters": [],
        "row_limit": row_limit,
        "order_desc": order_desc,
        "y_axis_format": number_format,
        "color_scheme": CHART_COLOR_SCHEME,
        "show_legend": len(metrics) > 1,
        "x_ticks_layout": "auto",
        "bottom_margin": "auto",
        "show_bar_value": False,
    }
    return _payload(name, "dist_bar", ds_id, params)


def table(name: str, ds_id: int, columns: List[str], order_by: Optional[str] = None,
          order_desc: bool = True, row_limit: int = 200,
          conditional_formatting: Optional[List[dict]] = None) -> dict:
    params = {
        "query_mode": "raw",
        "all_columns": columns,
        "adhoc_filters": [],
        "row_limit": row_limit,
        "server_pagination": False,
        "include_search": True,
        "table_timestamp_format": "smart_date",
        "color_pn": True,
        "conditional_formatting": conditional_formatting or [],
        "time_range": "No filter",
    }
    if order_by:
        params["order_by_cols"] = [json.dumps([order_by, not order_desc])]
    return _payload(name, "table", ds_id, params)


def gauge(name: str, ds_id: int, metric: dict, groupby: Optional[str] = None,
          min_val: float = 0, max_val: float = 150,
          intervals: str = "", interval_colors: str = "3,1,2",
          value_suffix: str = "%") -> dict:
    """Single-value gauge with a coloured band scale.

    ``intervals`` is a comma-separated list of band upper-bounds in the metric's
    own units (the last should equal ``max_val``); ``interval_colors`` indexes
    into the chart colour scheme. The default ``"3,1,2"`` maps the ascending
    bands to red -> amber -> green in d3Category10 (good for "higher is better"
    KPIs like margin, achievement and OTIF).
    """
    params = {
        "groupby": [groupby] if groupby else [],
        "metric": metric,
        "adhoc_filters": [],
        "row_limit": 10 if groupby else 1,
        "min_val": min_val,
        "max_val": max_val,
        "start_angle": 225,
        "end_angle": -45,
        "value_formatter": "{value}" + value_suffix,
        "show_pointer": True,
        "show_axis_tick": True,
        "show_split_line": True,
        "intervals": intervals,
        "intervalColorIndices": interval_colors,
        "time_range": "No filter",
        "color_scheme": CHART_COLOR_SCHEME,
    }
    return _payload(name, "gauge_chart", ds_id, params)


def timeseries_bar(name: str, ds_id: int, x_axis: str, metrics: List[dict],
                   time_grain: str = "P1M", number_format: str = MWK) -> dict:
    params = {
        "x_axis": x_axis,
        "time_grain_sqla": time_grain,
        "metrics": metrics,
        "groupby": [],
        "adhoc_filters": [],
        "row_limit": 10000,
        "x_axis_sort_asc": True,
        "y_axis_format": number_format,
        "show_legend": True,
        "time_range": "No filter",
        "show_value": False,
        "color_scheme": CHART_COLOR_SCHEME,
    }
    return _payload(name, "echarts_timeseries_bar", ds_id, params)


def timeseries_line(name: str, ds_id: int, x_axis: str, metrics: List[dict],
                    time_grain: str = "P1M", forecast: bool = False,
                    series: Optional[str] = None, number_format: str = MWK) -> dict:
    params = {
        "x_axis": x_axis,
        "time_grain_sqla": time_grain,
        "metrics": metrics,
        "groupby": [series] if series else [],
        "adhoc_filters": [],
        "row_limit": 10000,
        "x_axis_sort_asc": True,
        "y_axis_format": number_format,
        "show_legend": True,
        "time_range": "No filter",
        "markerEnabled": True,
        "color_scheme": CHART_COLOR_SCHEME,
    }
    if forecast:
        params.update({
            "forecastEnabled": True,
            "forecastPeriods": 4,
            "forecastInterval": 0.8,
        })
    return _payload(name, "echarts_timeseries_line", ds_id, params)


# --- conditional formatting helpers -----------------------------------------

def cf_greater(column: str, target: float, color: str = "#E04355") -> dict:
    """Highlight a numeric column red when it exceeds ``target``."""
    return {"operator": ">", "targetValue": target, "column": column, "colorScheme": color}


def cf_less(column: str, target: float, color: str = "#E04355") -> dict:
    return {"operator": "<", "targetValue": target, "column": column, "colorScheme": color}
