"""Modern SaaS dashboard theme for the Horizon dashboards.

Provides:
  * ``DASHBOARD_CSS`` - a shared CSS layer injected into every dashboard's
    ``css`` field. Matches the attached screenshot aesthetic: off-white canvas,
    white rounded cards, purple accents, prominent KPI tiles.
  * ``banner(title, subtitle, accent)`` - HTML for a greeting-style header card
    added as a Markdown component at the top of each dashboard.
  * ``BANNERS`` - per-dashboard subtitle text.

Targets Apache Superset 4.1.1 DOM class names (the pinned image).
"""

from __future__ import annotations

from typing import Dict

# Design tokens (screenshot-aligned)
_CANVAS = "#F5F6FA"
_CARD_BG = "#FFFFFF"
_CARD_BORDER = "#F0F0F5"
_PRIMARY = "#7B61FF"
_TEXT = "#1A1D26"
_TEXT_MUTED = "#8B8FA3"
_FONT = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"

# --- shared dashboard CSS ----------------------------------------------------
DASHBOARD_CSS = f"""
/* ============================ Canvas ============================ */
.dashboard,
.dashboard .grid-content,
.dashboard-content,
.grid-content {{
  background-color: {_CANVAS} !important;
  font-family: {_FONT} !important;
}}

.dashboard .dashboard-grid,
.grid-content .empty-droptarget {{
  background-color: transparent !important;
}}

.dashboard-grid .dashboard-row {{
  margin-bottom: 8px;
}}

/* Hide the in-grid duplicate title row; the Markdown banner replaces it */
.dashboard-grid .dashboard-component-header,
.dashboard-grid [data-test="dashboard-header-container"] {{
  display: none !important;
}}

/* ============================ Chart cards ============================ */
.dashboard-component-chart-holder,
.dashboard-component-chart-holder.fade-in {{
  background-color: {_CARD_BG} !important;
  border: 1px solid {_CARD_BORDER} !important;
  border-radius: 16px !important;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06) !important;
  padding: 4px 8px 6px 8px !important;
  overflow: visible !important;
}}

.dashboard-component-chart-holder:hover {{
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08) !important;
}}

/* Chart titles */
.dashboard-component-chart-holder .header-title,
.dashboard-component-chart-holder .header-title a,
.editable-title input,
.editable-title span {{
  font-family: {_FONT} !important;
  font-weight: 600 !important;
  font-size: 15px !important;
  color: {_TEXT} !important;
}}

.dashboard-component-chart-holder .header-controls {{
  opacity: 0.4;
}}

/* ============================ KPI / big number tiles ============================ */
.dashboard-component-chart-holder .header-line,
.superset-legacy-chart-big-number,
[data-test="big-number-font-size"] {{
  font-family: {_FONT} !important;
}}

.superset-legacy-chart-big-number .header-line {{
  font-weight: 700 !important;
  color: {_TEXT} !important;
}}

.superset-legacy-chart-big-number .subheader-line {{
  color: {_TEXT_MUTED} !important;
  font-weight: 500 !important;
  font-size: 12px !important;
}}

/* ============================ Tables ============================ */
.dashboard-component-chart-holder .table thead th,
.dashboard-component-chart-holder table thead th {{
  background-color: #FAFBFC !important;
  color: {_TEXT} !important;
  font-weight: 600 !important;
  border-bottom: 1px solid {_CARD_BORDER} !important;
}}

.dashboard-component-chart-holder .table tbody tr:nth-of-type(odd) {{
  background-color: #FCFCFD !important;
}}

.dashboard-component-chart-holder .table tbody tr:hover {{
  background-color: #F3F0FF !important;
}}

.dashboard-component-chart-holder .table td,
.dashboard-component-chart-holder .table th {{
  border-color: {_CARD_BORDER} !important;
}}

/* ============================ Filter bar ============================ */
.filter-bar,
[data-test="dashboard-filters-panel"] {{
  background-color: {_CARD_BG} !important;
  border-right: 1px solid {_CARD_BORDER} !important;
}}

.filter-bar .ant-select-selector,
[data-test="dashboard-filters-panel"] .ant-select-selector {{
  border-radius: 10px !important;
  border-color: {_CARD_BORDER} !important;
}}

/* ============================ Tabs ============================ */
.dashboard .ant-tabs-tab-active .ant-tabs-tab-btn {{
  color: {_PRIMARY} !important;
}}

.dashboard .ant-tabs-ink-bar {{
  background: {_PRIMARY} !important;
}}

/* ============================ Banner (Markdown component) ============================ */
.dashboard-component.dashboard-component-chart-holder.dashboard-markdown,
.dashboard-markdown {{
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  padding: 0 !important;
  overflow: visible !important;
  min-height: 0 !important;
}}

.dashboard-markdown .dashboard-component-chart-holder,
.dashboard-markdown .slice_container {{
  overflow: visible !important;
  height: auto !important;
  min-height: 0 !important;
}}

.dashboard-markdown .hzn-banner,
.hzn-banner {{
  font-family: {_FONT} !important;
  box-sizing: border-box;
}}
"""


# --- banner HTML -------------------------------------------------------------
def banner(title: str, subtitle: str, accent: str = _PRIMARY) -> str:
    """Return HTML for a compact greeting-style white header card."""
    return (
        f'<div class="hzn-banner" style="'
        f"background: {_CARD_BG};"
        "border-radius: 16px;"
        "padding: 16px 20px;"
        "margin: 0;"
        f"border: 1px solid {_CARD_BORDER};"
        "box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);"
        "display: flex;"
        "align-items: center;"
        "box-sizing: border-box;"
        f'color: {_TEXT};">'
        f'<div style="width: 4px; height: 36px; background: {accent};'
        'border-radius: 4px; margin-right: 16px; flex-shrink: 0;"></div>'
        '<div style="flex: 1; min-width: 0;">'
        f'<div style="font-size: 20px; font-weight: 700; line-height: 1.3;'
        f'color: {_TEXT};">{title}</div>'
        f'<div style="font-size: 13px; color: {_TEXT_MUTED}; margin-top: 2px;">'
        f'{subtitle}</div>'
        "</div>"
        f'<div style="margin-left: 12px; flex-shrink: 0; font-size: 11px;'
        f'font-weight: 600; color: {accent}; padding: 4px 12px; border-radius: 20px;'
        f'background: {accent}18;">Live</div>'
        "</div>"
    )


# --- per-dashboard banner content -------------------------------------------
BANNERS: Dict[str, Dict[str, str]] = {
    "Executive Dashboard": {
        "subtitle": "Revenue, margin, cash, receivables and branch split at a glance",
        "accent": _PRIMARY,
    },
    "Sales Analytics": {
        "subtitle": "Branch, route, product and salesperson performance with forecast and OTIF",
        "accent": _PRIMARY,
    },
    "Inventory": {
        "subtitle": "Stock levels, reorder alerts, aging and movement across locations",
        "accent": _PRIMARY,
    },
    "Debtors": {
        "subtitle": "Receivables aging, overdue customers, credit exposure and collection forecast",
        "accent": _PRIMARY,
    },
    "Finance": {
        "subtitle": "Cash position, bank balances, gross margin and profitability over time",
        "accent": _PRIMARY,
    },
    "Data Quality & Sync Monitor": {
        "subtitle": "Tally sync health, activity and the data-quality flags it raises",
        "accent": _PRIMARY,
    },
}
