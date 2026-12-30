"""Streamlit dashboard package for CivicPulse Phase 1."""

from civicpulse.dashboard.app import (
    format_dashboard_kpi_summary,
    load_dashboard_measures,
    render_dashboard,
)
from civicpulse.dashboard.data import (
    DashboardDataset,
    apply_dashboard_filters,
    build_category_breakdown_table,
    build_daily_trend,
    build_ranked_area_table,
    build_synthetic_preview_dataframe,
    get_filter_options,
    load_dashboard_dataset,
)

__all__ = [
    "DashboardDataset",
    "apply_dashboard_filters",
    "build_category_breakdown_table",
    "build_daily_trend",
    "build_ranked_area_table",
    "build_synthetic_preview_dataframe",
    "format_dashboard_kpi_summary",
    "get_filter_options",
    "load_dashboard_dataset",
    "load_dashboard_measures",
    "render_dashboard",
]
