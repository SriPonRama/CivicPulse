"""CivicPulse Streamlit Dashboard with LogicVeda-inspired SaaS layout & Golden Horizon UI."""

from __future__ import annotations

import html
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

import pandas as pd

from civicpulse.analytics.measures import (
    DataSource,
    ServiceMeasures,
    compute_service_measures,
)
from civicpulse.dashboard.charts import build_area_volume_chart, build_daily_trend_chart
from civicpulse.dashboard.data import (
    AREA_RANKING_LABEL,
    DEFAULT_CLEAN_PARQUET,
    DEFAULT_FACT_PARQUET,
    DashboardDataset,
    apply_dashboard_filters,
    build_category_breakdown_table,
    build_daily_trend,
    build_ranked_area_table,
    get_filter_options,
    load_dashboard_dataset,
)
from civicpulse.dashboard.styles import (
    CIVICPULSE_LOGO_SVG,
    UNSPLASH_NETWORK_IMAGES,
    build_golden_horizon_css,
)
from civicpulse.ingestion.loader import DEFAULT_DB_PATH

NAV_ITEMS: tuple[tuple[str, str], ...] = (
    ("Overview", ":material/home:"),
    ("Ticket Analytics", ":material/confirmation_number:"),
    ("Area Performance", ":material/location_on:"),
    ("Category Analysis", ":material/category:"),
    ("Daily Trends", ":material/trending_up:"),
    ("Data Information", ":material/database:"),
)
NAV_PAGES: tuple[str, ...] = tuple(label for label, _ in NAV_ITEMS)


def load_dashboard_measures(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
    exclude_provisional_categories: bool = True,
) -> ServiceMeasures:
    """Retrieve all five dashboard KPIs exclusively from the centralized measures module."""
    return compute_service_measures(
        source,
        start_date=start_date,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
        exclude_provisional_categories=exclude_provisional_categories,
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


def _file_mtime_key(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else -1.0


def _load_cached_dataset(db_path_str: str, allow_synthetic_fallback: bool = True) -> DashboardDataset:
    import streamlit as st

    @st.cache_data(ttl=300, show_spinner=False)
    def _cached(
        path_str: str,
        db_mtime: float,
        fact_pq_mtime: float,
        clean_pq_mtime: float,
        synth_fallback: bool,
    ) -> DashboardDataset:
        _ = (db_mtime, fact_pq_mtime, clean_pq_mtime)
        return load_dashboard_dataset(
            Path(path_str),
            allow_synthetic_fallback=synth_fallback,
        )

    db_p = Path(db_path_str)
    return _cached(
        db_path_str,
        _file_mtime_key(db_p),
        _file_mtime_key(DEFAULT_FACT_PARQUET),
        _file_mtime_key(DEFAULT_CLEAN_PARQUET),
        allow_synthetic_fallback,
    )


def _format_cell(val: object, suffix: str = "", default: str = "N/A") -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return default
    if isinstance(val, int):
        return f"{val:,}{suffix}"
    if isinstance(val, float):
        return f"{val:.2f}{suffix}"
    return html.escape(str(val)) + suffix


def _render_ranked_html_table(ranked_df: pd.DataFrame) -> str:
    """Render ranked areas HTML table with golden highlight on top-ranked rows."""
    headers = [
        "Rank",
        "Area",
        "Volume",
        "Closed",
        "Backlog",
        "Median TTC (Prov.)",
        "SLA % (Valid Plans)",
    ]
    th_html = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    rows_html: list[str] = []
    for _, row in ranked_df.iterrows():
        rank_val = int(row["Rank"])
        row_cls = ' class="gh-top-rank"' if rank_val <= 3 else ""
        sla_text = (
            f"{float(row['SLA Compliance (%)']):.2f}% ({int(row['SLA Eligible Closed']):,})"
            if row["SLA Compliance (%)"] is not None and not pd.isna(row["SLA Compliance (%)"])
            else "N/A (Unknown plans)"
        )
        med_text = _format_cell(
            row["Median Time to Close (Provisional hrs)"],
            suffix=" hrs",
            default="N/A",
        )
        cells = [
            f"<td>#{rank_val}</td>",
            f"<td>{html.escape(str(row['Area']))}</td>",
            f"<td>{int(row['Ticket Volume']):,}</td>",
            f"<td>{int(row['Closed Tickets']):,}</td>",
            f"<td>{int(row['Open Backlog']):,}</td>",
            f"<td>{med_text}</td>",
            f"<td>{html.escape(sla_text)}</td>",
        ]
        rows_html.append(f"<tr{row_cls}>{''.join(cells)}</tr>")

    return (
        '<div class="gh-table-wrap gh-scroll-reveal">'
        '<table class="gh-ranked-table">'
        f"<thead><tr>{th_html}</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )


def _render_kpi_cards(measures: ServiceMeasures) -> str:
    formatted = format_dashboard_kpi_summary(measures)
    notes = {
        "Ticket Volume": "Qualifying deduplicated tickets",
        "Median Time to Close (Provisional)": f"{measures.closed_ticket_count:,} closed · CREATED→CLOSED",
        "P90 Time to Close (Provisional)": "DuckDB QUANTILE_CONT (0.90)",
        "Open Backlog": f"{measures.awaiting_customer_count:,} AWAITING CUSTOMER · {measures.missing_state_unclosed_count:,} missing-state excl.",
        "Share Closed Within Allowed Time": f"{measures.sla_met_count:,}/{measures.sla_eligible_closed_count:,} known-plan closed (24h/4h)",
    }
    cards = []
    for label, value in formatted.items():
        cards.append(
            '<div class="gh-kpi-card">'
            f'<div class="gh-kpi-label">{html.escape(label)}</div>'
            f'<div class="gh-kpi-value">{html.escape(value)}</div>'
            f'<div class="gh-kpi-note">{html.escape(notes[label])}</div>'
            "</div>"
        )
    return f'<div class="gh-kpi-grid">{"".join(cards)}</div>'


def _render_topbar(*, active_page: str) -> None:
    import streamlit as st

    st.markdown(
        f"""
        <div class="gh-topbar">
            <div class="gh-topbar-left">
                <span class="gh-crumb">CivicPulse <span class="gh-crumb-sep">/</span></span>
                <span class="gh-topbar-page">{html.escape(active_page)}</span>
            </div>
            <div class="gh-topbar-right">
                <a class="gh-home-link" href="?view=landing" target="_self" title="Return to CivicPulse Landing Page">&#8592; Home</a>
                <span class="gh-status-pill gh-status-pill--gold"><span class="gh-status-dot"></span>Tarang Broadband · Phase 1</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_hero(
    *,
    page_title: str,
    page_subtitle: str,
    start_date: date | None,
    end_date: date | None,
) -> None:
    import streamlit as st

    hero_img = UNSPLASH_NETWORK_IMAGES["hero_infrastructure"]
    date_chip = (
        f"Window: {start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')}"
        if start_date and end_date
        else "All Available Dates"
    )
    st.markdown(
        f"""
        <div class="gh-hero">
            <img class="gh-hero-media" src="{html.escape(hero_img['url'])}" alt="{html.escape(hero_img['alt'])}" onerror="this.style.display='none'" />
            <div class="gh-hero-overlay">
                <div>
                    <h1 class="gh-hero-title">{html.escape(page_title)}</h1>
                    <p class="gh-hero-sub">{html.escape(page_subtitle)}</p>
                </div>
                <div class="gh-hero-datechip">{html.escape(date_chip)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_visual_accent(image_key: str, title: str, detail: str) -> None:
    import streamlit as st

    img = UNSPLASH_NETWORK_IMAGES[image_key]
    st.markdown(
        f"""
        <div class="gh-accent-strip gh-scroll-reveal">
            <img src="{html.escape(img['url'])}" alt="{html.escape(img['alt'])}" loading="lazy" onerror="this.style.display='none'" />
            <div>
                <div style="font-weight:700; color:#292923; font-size:0.89rem;">{html.escape(title)}</div>
                <div style="color:#77746B; font-size:0.80rem; margin-top:0.15rem;">{html.escape(detail)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_dashboard(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Render the redesigned CivicPulse Golden Horizon SaaS dashboard."""
    import streamlit as st

    st.set_page_config(
        page_title="CivicPulse · Service Intelligence",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(build_golden_horizon_css(), unsafe_allow_html=True)

    dataset = _load_cached_dataset(str(db_path), allow_synthetic_fallback=True)

    if st.session_state.get("nav_page") not in NAV_PAGES:
        st.session_state["nav_page"] = NAV_PAGES[0]

    with st.sidebar:
        st.markdown(
            f"""
            <div class="gh-brand-header">
                {CIVICPULSE_LOGO_SVG}
                <div>
                    <div class="gh-brand-title">CivicPulse</div>
                    <div class="gh-brand-sub">Service Intelligence</div>
                </div>
            </div>
            <div class="gh-nav-group-label">Dashboard</div>
            """,
            unsafe_allow_html=True,
        )

        current_page = str(st.session_state["nav_page"])
        for label, icon_name in NAV_ITEMS:
            is_active = current_page == label
            if st.button(
                label,
                key=f"nav_btn_{label}",
                icon=icon_name,
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                if st.session_state["nav_page"] != label:
                    st.session_state["nav_page"] = label
                    st.rerun()

        st.markdown("---")
        exclude_provisional = st.checkbox(
            "Exclude provisional categories",
            value=True,
            help=(
                "Excludes INSTALLATION and BILLING provisionally (pending Anoop Menon). "
                "TEST rows are always excluded."
            ),
            key="exclude_provisional_toggle",
        )

    active_page = str(st.session_state["nav_page"])

    min_date, max_date, all_categories, all_areas = get_filter_options(
        dataset.df, exclude_provisional_categories=exclude_provisional
    )

    if st.session_state.get("filter_categories_select") is None:
        st.session_state["filter_categories_select"] = list(all_categories)
    else:
        st.session_state["filter_categories_select"] = [
            c for c in st.session_state["filter_categories_select"] if c in all_categories
        ]

    if st.session_state.get("filter_areas_select") is None:
        st.session_state["filter_areas_select"] = list(all_areas)
    else:
        st.session_state["filter_areas_select"] = [
            a for a in st.session_state["filter_areas_select"] if a in all_areas
        ]

    if min_date and max_date:
        cur_start = st.session_state.get("filter_start_date")
        if not isinstance(cur_start, date):
            st.session_state["filter_start_date"] = min_date
        else:
            st.session_state["filter_start_date"] = max(min_date, min(max_date, cur_start))

        cur_end = st.session_state.get("filter_end_date")
        if not isinstance(cur_end, date):
            st.session_state["filter_end_date"] = max_date
        else:
            st.session_state["filter_end_date"] = max(min_date, min(max_date, cur_end))

    start_date: date | None = st.session_state.get("filter_start_date", min_date)
    end_date: date | None = st.session_state.get("filter_end_date", max_date)
    date_valid = True

    _render_topbar(active_page=active_page)

    page_meta = {
        "Overview": (
            "Service Performance Overview",
            "Centralized complaint volume, provisional time-to-close, open backlog, ranked areas, and daily trends.",
        ),
        "Ticket Analytics": (
            "Ticket Analytics & Eligibility",
            "SLA compliance breakdown, customer waiting-time separation, and diagnostic counts.",
        ),
        "Area Performance": (
            "Area Performance Ranking",
            "Service areas ranked by qualifying ticket volume across Kochi, Thrissur, Alappuzha, and Unallocated.",
        ),
        "Category Analysis": (
            "Fault Category & Group Analysis",
            "Granular fault categories mapped to confirmed post-February fault groups.",
        ),
        "Daily Trends": (
            "Daily Complaint Volume Trends",
            "Daily complaint arrival trajectory by CREATED date with zero-filled calendar gaps.",
        ),
        "Data Information": (
            "Data Governance & Limitations",
            "Active source provenance, privacy guardrails, provisional exclusions, and open client items.",
        ),
    }
    page_title, page_subtitle = page_meta[active_page]
    _render_hero(
        page_title=page_title,
        page_subtitle=page_subtitle,
        start_date=start_date if isinstance(start_date, date) else min_date,
        end_date=end_date if isinstance(end_date, date) else max_date,
    )

    # Interactive Filter Bar (persistent across all navigation pages)
    with st.container():
        hdr_left, hdr_right = st.columns([5.2, 1.0])
        with hdr_left:
            st.markdown('<div class="gh-filter-label">Active Filters</div>', unsafe_allow_html=True)
        with hdr_right:
            if st.button("Reset Filters", key="reset_filters_btn", width="stretch"):
                if min_date and max_date:
                    st.session_state["filter_start_date"] = min_date
                    st.session_state["filter_end_date"] = max_date
                st.session_state["filter_categories_select"] = list(all_categories)
                st.session_state["filter_areas_select"] = list(all_areas)
                st.session_state["all_categories_checkbox"] = bool(all_categories)
                st.session_state["all_areas_checkbox"] = bool(all_areas)
                st.rerun()

        f_col1, f_col2, f_col3, f_col4 = st.columns([1.05, 1.05, 1.95, 1.95])
        with f_col1:
            if min_date and max_date:
                start_date = st.date_input(
                    "Start Date (CREATED)",
                    min_value=min_date,
                    max_value=max_date,
                    key="filter_start_date",
                )
        with f_col2:
            if min_date and max_date:
                end_date = st.date_input(
                    "End Date (CREATED)",
                    min_value=min_date,
                    max_value=max_date,
                    key="filter_end_date",
                )

        if start_date is not None and end_date is not None and start_date > end_date:
            date_valid = False
            st.error(
                f"Invalid date range: Start Date ({start_date.isoformat()}) cannot exceed End Date ({end_date.isoformat()})."
            )

        with f_col3:
            def _on_all_categories_toggle() -> None:
                if st.session_state.get("all_categories_checkbox"):
                    st.session_state["filter_categories_select"] = list(all_categories)
                else:
                    st.session_state["filter_categories_select"] = []

            def _sync_all_categories_checkbox() -> None:
                selected = set(st.session_state.get("filter_categories_select", []))
                st.session_state["all_categories_checkbox"] = (
                    bool(all_categories) and selected == set(all_categories)
                )

            st.session_state["all_categories_checkbox"] = (
                bool(all_categories)
                and set(st.session_state["filter_categories_select"]) == set(all_categories)
            )
            st.checkbox(
                "All Categories",
                key="all_categories_checkbox",
                on_change=_on_all_categories_toggle,
            )
            selected_categories = st.multiselect(
                "Fault Categories",
                options=all_categories,
                key="filter_categories_select",
                on_change=_sync_all_categories_checkbox,
                placeholder="Choose fault categories...",
            )

        with f_col4:
            def _on_all_areas_toggle() -> None:
                if st.session_state.get("all_areas_checkbox"):
                    st.session_state["filter_areas_select"] = list(all_areas)
                else:
                    st.session_state["filter_areas_select"] = []

            def _sync_all_areas_checkbox() -> None:
                selected = set(st.session_state.get("filter_areas_select", []))
                st.session_state["all_areas_checkbox"] = (
                    bool(all_areas) and selected == set(all_areas)
                )

            st.session_state["all_areas_checkbox"] = (
                bool(all_areas)
                and set(st.session_state["filter_areas_select"]) == set(all_areas)
            )
            st.checkbox(
                "All Areas",
                key="all_areas_checkbox",
                on_change=_on_all_areas_toggle,
            )
            selected_areas = st.multiselect(
                "Service Areas",
                options=all_areas,
                key="filter_areas_select",
                on_change=_sync_all_areas_checkbox,
                placeholder="Choose service areas...",
            )

    if not date_valid:
        return

    filtered_df = apply_dashboard_filters(
        dataset.df,
        start_date=start_date,
        end_date=end_date,
        categories=selected_categories,
        areas=selected_areas,
        exclude_provisional_categories=exclude_provisional,
    )

    measures = load_dashboard_measures(
        filtered_df,
        start_date=start_date,
        end_date=end_date,
        exclude_provisional_categories=exclude_provisional,
    )
    ranked_df = build_ranked_area_table(
        filtered_df,
        start_date=start_date,
        end_date=end_date,
        exclude_provisional_categories=exclude_provisional,
    )
    daily_df = build_daily_trend(
        filtered_df,
        start_date=start_date,
        end_date=end_date,
        exclude_provisional_categories=exclude_provisional,
    )
    category_df = build_category_breakdown_table(
        filtered_df,
        start_date=start_date,
        end_date=end_date,
        exclude_provisional_categories=exclude_provisional,
    )

    if active_page != "Data Information":
        st.markdown(_render_kpi_cards(measures), unsafe_allow_html=True)

    if active_page == "Overview":
        if filtered_df.empty:
            st.info("No tickets match the active Date, Category, and Area filters.")
        else:
            left_col, right_col = st.columns([1.15, 1.0], gap="medium")
            with left_col:
                st.markdown(
                    f'<div class="gh-panel"><div class="gh-panel-title">{AREA_RANKING_LABEL}</div>'
                    '<p class="gh-panel-sub">Top 3 areas highlighted in gold · SLA excludes UNKNOWN plans.</p></div>',
                    unsafe_allow_html=True,
                )
                st.markdown(_render_ranked_html_table(ranked_df), unsafe_allow_html=True)

            with right_col:
                st.markdown(
                    '<div class="gh-panel"><div class="gh-panel-title">Daily Ticket Trend (by CREATED Date)</div>'
                    '<p class="gh-panel-sub">Hover over points for daily volume and same-day closures.</p></div>',
                    unsafe_allow_html=True,
                )
                st.altair_chart(build_daily_trend_chart(daily_df), width="stretch")

        _render_visual_accent(
            "fiber_cabling",
            "Operational Context · Provisional Time-to-Close",
            (
                "Elapsed durations reflect CREATED to CLOSED (~60% auto-close ~48h after resolution; "
                "RESOLVED rule pending Ms. Pillai). Waiting time is unavailable in current exports."
            ),
        )

    elif active_page == "Ticket Analytics":
        st.markdown(
            '<div class="gh-panel"><div class="gh-panel-title">SLA & Eligibility Breakdown</div>'
            '<p class="gh-panel-sub">Centralized service-measure diagnostics across the active filter scope.</p></div>',
            unsafe_allow_html=True,
        )
        diag_rows = [
            {"Measure / Diagnostic": "Qualifying Ticket Volume", "Value": f"{measures.ticket_volume:,}"},
            {"Measure / Diagnostic": "Closed Tickets (Valid Non-Negative Duration)", "Value": f"{measures.closed_ticket_count:,}"},
            {"Measure / Diagnostic": "SLA Eligible Closed (HOME 24h / BUSINESS 4h)", "Value": f"{measures.sla_eligible_closed_count:,}"},
            {"Measure / Diagnostic": "SLA Met Count", "Value": f"{measures.sla_met_count:,}"},
            {"Measure / Diagnostic": "UNKNOWN-Plan Closed (Excluded from SLA %)", "Value": f"{measures.unknown_plan_closed_count:,}"},
            {"Measure / Diagnostic": "Open Backlog (OPEN + AWAITING CUSTOMER)", "Value": f"{measures.open_backlog:,}"},
            {"Measure / Diagnostic": "AWAITING CUSTOMER (Waiting Time Unknown)", "Value": f"{measures.awaiting_customer_count:,}"},
            {"Measure / Diagnostic": "Missing-State Unclosed (Excluded from Backlog)", "Value": f"{measures.missing_state_unclosed_count:,}"},
        ]
        st.dataframe(pd.DataFrame(diag_rows), width="stretch", hide_index=True)

    elif active_page == "Area Performance":
        if ranked_df.empty:
            st.info("No area records match the active filters.")
        else:
            st.markdown(
                f'<div class="gh-panel"><div class="gh-panel-title">{AREA_RANKING_LABEL}</div>'
                '<p class="gh-panel-sub">Descending by qualifying volume with provisional time-to-close and valid-plan SLA %.</p></div>',
                unsafe_allow_html=True,
            )
            st.markdown(_render_ranked_html_table(ranked_df), unsafe_allow_html=True)
            st.markdown(
                '<div class="gh-panel gh-scroll-reveal" style="margin-top:0.9rem;"><div class="gh-panel-title">Area Volume Comparison</div>'
                '<p class="gh-panel-sub">Top 12 active service areas in the selected scope.</p></div>',
                unsafe_allow_html=True,
            )
            st.altair_chart(build_area_volume_chart(ranked_df), width="stretch")

    elif active_page == "Category Analysis":
        if category_df.empty:
            st.info("No fault-category records match the active filters.")
        else:
            st.markdown(
                '<div class="gh-panel"><div class="gh-panel-title">Fault Category & Fault Group Breakdown</div>'
                '<p class="gh-panel-sub">Post-February fault groups confirmed; legacy pre-February mapping pending Ms. Nair.</p></div>',
                unsafe_allow_html=True,
            )
            st.dataframe(category_df, width="stretch", hide_index=True)

    elif active_page == "Daily Trends":
        if daily_df.empty:
            st.info("No daily trend points match the active filters.")
        else:
            st.markdown(
                '<div class="gh-panel"><div class="gh-panel-title">Daily Ticket Volume Trend (CREATED Date)</div>'
                '<p class="gh-panel-sub">Missing dates within the selected range are zero-filled accurately.</p></div>',
                unsafe_allow_html=True,
            )
            st.altair_chart(build_daily_trend_chart(daily_df), width="stretch")
            display_daily = daily_df.rename(
                columns={
                    "ticket_date": "Created Date",
                    "ticket_volume": "Ticket Volume",
                    "closed_tickets_created_day": "Closed (of Created Day)",
                }
            )
            st.dataframe(display_daily, width="stretch", hide_index=True)

    elif active_page == "Data Information":
        _render_visual_accent(
            "regional_connectivity",
            "Data Privacy, Provenance & Open Client Dependencies",
            "Customer names (CUST_NAME) and phone numbers (PHONE) are stripped during ingestion and never exposed.",
        )
        st.markdown(
            f"""
            <div class="gh-panel" style="margin-top:0.85rem;">
                <div class="gh-panel-title">Active Dataset & Governance Summary</div>
                <ul style="margin-top:0.55rem; color:#292923; font-size:0.88rem; line-height:1.6;">
                    <li><strong>Data Source:</strong> {html.escape(dataset.source_label)}</li>
                    <li><strong>Qualifying Volume (Filtered):</strong> {measures.ticket_volume:,}</li>
                    <li><strong>Exclusions:</strong> <code>TEST</code> always excluded; provisional <code>INSTALLATION</code>/<code>BILLING</code> exclusion = <code>{exclude_provisional}</code> (pending Anoop Menon).</li>
                    <li><strong>SLA Policy:</strong> HOME = 24h, BUSINESS = 4h; UNKNOWN plans excluded from denominator.</li>
                    <li><strong>Provisional Time-to-Close:</strong> Uses <code>CREATED</code> to <code>CLOSED</code> (~60% auto-close 48h after resolution; pending Ms. Pillai).</li>
                    <li><strong>Waiting Time &amp; Outages:</strong> Waiting time unavailable (<code>AWAITING CUSTOMER</code> reported separately); dual outage views await NOC outage log.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    render_dashboard()
