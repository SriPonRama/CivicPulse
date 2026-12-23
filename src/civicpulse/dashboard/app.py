"""Minimal Streamlit dashboard consuming centralized CivicPulse service measures."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Sequence

import duckdb

from civicpulse.analytics.measures import (
    DataSource,
    ServiceMeasures,
    compute_service_measures,
)
from civicpulse.ingestion.loader import DEFAULT_DB_PATH


def load_dashboard_measures(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
) -> ServiceMeasures:
    """Retrieve all five dashboard KPIs exclusively from the centralized measures module."""
    return compute_service_measures(
        source,
        start_date=start_date,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
    )


def format_dashboard_kpi_summary(measures: ServiceMeasures) -> dict[str, str]:
    """Format centralized ServiceMeasures values for display without recalculating metrics."""
    median_str = (
        f"{measures.median_time_to_close_hours:.2f} hrs"
        if measures.median_time_to_close_hours is not None
        else "N/A"
    )
    p90_str = (
        f"{measures.p90_time_to_close_hours:.2f} hrs"
        if measures.p90_time_to_close_hours is not None
        else "N/A"
    )
    sla_str = (
        f"{measures.share_closed_within_sla:.1f}%"
        if measures.share_closed_within_sla is not None
        else "N/A"
    )
    return {
        "Ticket Volume": f"{measures.ticket_volume:,}",
        "Median Time to Close (Provisional)": median_str,
        "P90 Time to Close (Provisional)": p90_str,
        "Open Backlog": f"{measures.open_backlog:,}",
        "Share Closed Within Allowed Time": sla_str,
    }


def _discover_filter_options(db_path: Path) -> tuple[list[str], list[str]]:
    """Read distinct area and issue_category filter values from DuckDB if available."""
    if not db_path.exists():
        return [], []
    with duckdb.connect(str(db_path), read_only=True) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables"
            ).fetchall()
        }
        target = "fact_tickets" if "fact_tickets" in tables else (
            "tickets_clean" if "tickets_clean" in tables else None
        )
        if target is None:
            return [], []
        areas = [
            str(row[0])
            for row in conn.execute(
                f"SELECT DISTINCT area FROM {target} WHERE area IS NOT NULL ORDER BY area"
            ).fetchall()
        ]
        categories = [
            str(row[0])
            for row in conn.execute(
                f"SELECT DISTINCT issue_category FROM {target} WHERE issue_category IS NOT NULL ORDER BY issue_category"
            ).fetchall()
        ]
        return areas, categories


def render_dashboard(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Render the minimal CivicPulse Streamlit KPI view backed by centralized measures."""
    import streamlit as st

import utils.transport
import utils.session
    st.set_page_config(page_title="CivicPulse – Service Analytics", layout="wide")
    st.title("CivicPulse – Service Measures Overview")

    if not db_path.exists():
        st.warning(
            f"Analytical database not found at `{db_path}`. "
            "Run the ingestion and SQL pipeline before launching the dashboard."
        )
        return

    areas, categories = _discover_filter_options(db_path)

    st.sidebar.header("Filters")
    selected_areas = st.sidebar.multiselect("Area", options=areas)
    selected_categories = st.sidebar.multiselect("Fault Category", options=categories)
    use_dates = st.sidebar.checkbox("Filter by created date range", value=False)
    start_date: date | None = None
    end_date: date | None = None
    if use_dates:
        start_date = st.sidebar.date_input("Start date", value=date(2025, 11, 1))
        end_date = st.sidebar.date_input("End date", value=date(2026, 10, 31))

    measures = load_dashboard_measures(
        db_path,
        start_date=start_date,
        end_date=end_date,
        areas=selected_areas or None,
        issue_categories=selected_categories or None,
    )
    formatted = format_dashboard_kpi_summary(measures)

    cols = st.columns(5)
    for col, (label, value) in zip(cols, formatted.items()):
        col.metric(label=label, value=value)

    st.caption(
        f"Duration basis: {measures.time_to_close_basis} | "
        f"Percentile convention: {measures.percentile_method} | "
        f"AWAITING CUSTOMER tickets (waiting time unknown): {measures.awaiting_customer_count} | "
        f"Closed UNKNOWN-plan tickets excluded from SLA denominator: {measures.unknown_plan_closed_count} | "
        f"Unclosed records with missing state (excluded from confirmed backlog): {measures.missing_state_unclosed_count} | "
        f"Provisional INSTALLATION/BILLING exclusions applied: {measures.provisional_exclusions_applied}"
    )
    st.info(
        "Limitations: CLOSED timestamps may reflect ~48h automatic closure rather than true "
        "RESOLVED time; customer waiting time is unavailable in exports; installation/billing "
        "exclusions and dual outage views remain pending client confirmation/NOC log."
    )


if __name__ == "__main__":
    render_dashboard()
