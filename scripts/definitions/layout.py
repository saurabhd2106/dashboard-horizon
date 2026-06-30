"""Helpers that turn declarative dashboard rows into Superset layout JSON."""

from __future__ import annotations

import re
from typing import Dict, List


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_position(title: str, rows: List[List[dict]], banner_html: str = None) -> dict:
    """Build a Superset ``position_json`` from rows of placed cells.

    Each cell must already carry ``chart_id``, ``w``, ``h`` and ``name``.
    Grid is 12 columns wide; ``w`` is the column span, ``h`` the row height.
    When ``banner_html`` is given, a full-width Markdown banner is inserted as
    the first row of the grid.
    """
    pos: Dict[str, dict] = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": title}},
    }
    if banner_html:
        pos["HEADER_ID"]["meta"]["text"] = ""
        banner_row_id = "ROW-BANNER"
        markdown_id = "MARKDOWN-BANNER"
        pos[markdown_id] = {
            "type": "MARKDOWN",
            "id": markdown_id,
            "children": [],
            "meta": {"width": 12, "height": 11, "code": banner_html},
            "parents": ["ROOT_ID", "GRID_ID", banner_row_id],
        }
        pos[banner_row_id] = {
            "type": "ROW",
            "id": banner_row_id,
            "children": [markdown_id],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "parents": ["ROOT_ID", "GRID_ID"],
        }
        pos["GRID_ID"]["children"].append(banner_row_id)
    for r, row in enumerate(rows):
        row_id = f"ROW-{r}"
        child_ids: List[str] = []
        for cell in row:
            comp_id = f"CHART-{cell['chart_id']}"
            pos[comp_id] = {
                "type": "CHART",
                "id": comp_id,
                "children": [],
                "meta": {
                    "chartId": cell["chart_id"],
                    "width": cell["w"],
                    "height": cell["h"],
                    "sliceName": cell["name"],
                },
                "parents": ["ROOT_ID", "GRID_ID", row_id],
            }
            child_ids.append(comp_id)
        pos[row_id] = {
            "type": "ROW",
            "id": row_id,
            "children": child_ids,
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "parents": ["ROOT_ID", "GRID_ID"],
        }
        pos["GRID_ID"]["children"].append(row_id)
    return pos


def build_native_filters(filters: List[dict], chart_ids: List[int]) -> List[dict]:
    """Build ``native_filter_configuration`` entries scoped to the given charts.

    Each filter dict needs: name, type (filter_select|filter_time|filter_range),
    and for select/range filters a resolved ``dataset_id`` and ``column``.
    """
    cfg: List[dict] = []
    for f in filters:
        fid = "NATIVE_FILTER-" + _slug(f["name"])
        entry = {
            "id": fid,
            "name": f["name"],
            "filterType": f["type"],
            "type": "NATIVE_FILTER",
            "cascadeParentIds": [],
            "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
            "chartsInScope": chart_ids,
            "tabsInScope": [],
            "defaultDataMask": {"filterState": {}, "extraFormData": {}},
        }
        if f["type"] == "filter_time":
            entry["targets"] = [{}]
            entry["controlValues"] = {}
        elif f["type"] == "filter_range":
            entry["targets"] = [{"datasetId": f["dataset_id"], "column": {"name": f["column"]}}]
            entry["controlValues"] = {"enableEmptyFilter": False}
        else:
            entry["targets"] = [{"datasetId": f["dataset_id"], "column": {"name": f["column"]}}]
            entry["controlValues"] = {
                "enableEmptyFilter": False,
                "multiSelect": True,
                "searchAllOptions": False,
                "inverseSelection": False,
                "defaultToFirstItem": False,
            }
        cfg.append(entry)
    return cfg


def json_metadata(native_filters: List[dict]) -> dict:
    return {
        "color_scheme": "d3Category10",
        "refresh_frequency": 0,
        "expanded_slices": {},
        "label_colors": {
            "Blantyre": "#7B61FF",
            "Lilongwe": "#45B7D1",
            "Beverages": "#7B61FF",
            "Spreads": "#F5C518",
            "Staples": "#45B7D1",
            "Cereals": "#2D2D2D",
            "Baby Care": "#9B59B6",
        },
        "shared_label_colors": {},
        "color_scheme_domain": [],
        "cross_filters_enabled": True,
        "default_filters": "{}",
        "filter_scopes": {},
        "chart_configuration": {},
        "global_chart_configuration": {},
        "native_filter_configuration": native_filters,
    }
