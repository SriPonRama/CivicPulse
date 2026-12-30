"""Unit and Streamlit AppTest verification for CivicPulse Week 3 Dashboard."""

from __future__ import annotations

import importlib
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from civicpulse.analytics.measures import compute_service_measures
from civicpulse.dashboard import (
    apply_dashboard_filters,
    build_category_breakdown_table,
    build_daily_trend,
    build_ranked_area_table,
    format_dashboard_kpi_summary,
    get_filter_options,
    load_dashboard_dataset,
    load_dashboard_measures,
)
from civicpulse.dashboard.charts import build_area_volume_chart, build_daily_trend_chart
from civicpulse.dashboard.data import AREA_RANKING_LABEL
from civicpulse.dashboard.styles import GOLDEN_HORIZON_PALETTE, UNSPLASH_NETWORK_IMAGES


def _hand_made_dashboard_df() -> pd.DataFrame:
    """Small deterministic synthetic fixture with known filter, ranking, and daily results."""
    return pd.DataFrame(
        [
            {
                "ticket_id": "SYN_D1",
                "created_at": datetime(2025, 11, 1, 9, 0),
                "closed_at": datetime(2025, 11, 1, 13, 0),  # 4h, HOME <= 24h (met)
                "issue_category": "NO INTERNET",
                "issue_raw": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "channel": "APP",
                "customer_id": "C001",
                "plan_group": "HOME",
                "ticket_month": "2025-11",
                "CUST_NAME": "PII Person One",
                "PHONE": "9999900001",
            },
            {
                "ticket_id": "SYN_D2",
                "created_at": datetime(2025, 11, 1, 10, 0),
                "closed_at": datetime(2025, 11, 1, 16, 0),  # 6h, BUSINESS > 4h (breach)
                "issue_category": "NO INTERNET",
                "issue_raw": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "channel": "PHONE",
                "customer_id": "C002",
                "plan_group": "BUSINESS",
                "ticket_month": "2025-11",
                "CUST_NAME": "PII Person Two",
                "PHONE": "9999900002",
            },
            {
                "ticket_id": "SYN_D3",
                "created_at": datetime(2025, 11, 3, 8, 0),
                "closed_at": datetime(2025, 11, 3, 14, 0),  # 6h, UNKNOWN plan
                "issue_category": "SLOW SPEED",
                "issue_raw": "SLOW SPEED",
                "area": "",  # Must normalize to Unallocated
                "state": "CLOSED",
                "channel": "APP",
                "customer_id": "C003",
                "plan_group": "UNKNOWN",
                "ticket_month": "2025-11",
                "CUST_NAME": "PII Person Three",
                "PHONE": "9999900003",
            },
            {
                "ticket_id": "SYN_D4",
                "created_at": datetime(2025, 11, 4, 12, 0),
                "closed_at": None,
                "issue_category": "LINK DOWN",
                "issue_raw": "LINK DOWN",
                "area": "EDAPPALLY",
                "state": "OPEN",
                "channel": "WHATSAPP",
                "customer_id": "C004",
                "plan_group": "HOME",
                "ticket_month": "2025-11",
                "CUST_NAME": "PII Person Four",
                "PHONE": "9999900004",
            },
            {
                "ticket_id": "SYN_D5",
                "created_at": datetime(2025, 11, 4, 15, 0),
                "closed_at": datetime(2025, 11, 4, 17, 0),  # 2h, BUSINESS <= 4h (met)
                "issue_category": "NO INTERNET",
                "issue_raw": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "channel": "APP",
                "customer_id": "C005",
                "plan_group": "BUSINESS",
                "ticket_month": "2025-11",
                "CUST_NAME": "PII Person Five",
                "PHONE": "9999900005",
            },
            # Confirmed TEST row (always excluded)
            {
                "ticket_id": "SYN_TEST",
                "created_at": datetime(2025, 11, 2, 9, 0),
                "closed_at": datetime(2025, 11, 2, 10, 0),
                "issue_category": "TEST",
                "issue_raw": "TEST",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "channel": "APP",
                "customer_id": "C999",
                "plan_group": "HOME",
                "ticket_month": "2025-11",
                "CUST_NAME": "Test User",
                "PHONE": "9999999999",
            },
            # Provisional INSTALLATION row (excluded when exclude_provisional_categories=True)
            {
                "ticket_id": "SYN_INST",
                "created_at": datetime(2025, 11, 2, 11, 0),
                "closed_at": datetime(2025, 11, 2, 14, 0),
                "issue_category": "INSTALLATION",
                "issue_raw": "INSTALLATION",
                "area": "ALUVA",
                "state": "CLOSED",
                "channel": "PHONE",
                "customer_id": "C998",
                "plan_group": "HOME",
                "ticket_month": "2025-11",
                "CUST_NAME": "Install User",
                "PHONE": "9999999998",
            },
        ]
    )


def test_dashboard_module_imports() -> None:
    """1. Dashboard package, submodules, and root app.py import cleanly."""
    for mod_name in (
        "app",
        "civicpulse.dashboard",
        "civicpulse.dashboard.app",
        "civicpulse.dashboard.data",
        "civicpulse.dashboard.charts",
        "civicpulse.dashboard.styles",
    ):
        assert importlib.import_module(mod_name) is not None

    assert AREA_RANKING_LABEL == "Areas ranked by ticket volume"
    assert set(GOLDEN_HORIZON_PALETTE.values())
    assert len(UNSPLASH_NETWORK_IMAGES) >= 2


def test_date_category_area_and_combined_filters() -> None:
    """2, 3, 4, 5. Date, category, area, and combined filters work deterministically."""
    df = _hand_made_dashboard_df()

    min_d, max_d, cats, areas = get_filter_options(df, exclude_provisional_categories=True)
    assert min_d == date(2025, 11, 1)
    assert max_d == date(2025, 11, 4)
    assert cats == ["LINK DOWN", "NO INTERNET", "SLOW SPEED"]
    assert areas == ["EDAPPALLY", "KAKKANAD", "Unallocated"]

    # Date filter only: Nov 1 to Nov 3 -> SYN_D1, SYN_D2, SYN_D3
    date_filtered = apply_dashboard_filters(
        df, start_date=date(2025, 11, 1), end_date=date(2025, 11, 3)
    )
    assert sorted(date_filtered["ticket_id"]) == ["SYN_D1", "SYN_D2", "SYN_D3"]

    # Invalid date range raises ValueError
    with pytest.raises(ValueError, match="start_date"):
        apply_dashboard_filters(df, start_date=date(2025, 11, 4), end_date=date(2025, 11, 1))

    # Category filter only
    cat_filtered = apply_dashboard_filters(df, categories=["SLOW SPEED", "LINK DOWN"])
    assert sorted(cat_filtered["ticket_id"]) == ["SYN_D3", "SYN_D4"]

    # Provisional toggle includes INSTALLATION while still excluding TEST
    with_provisional = apply_dashboard_filters(df, exclude_provisional_categories=False)
    assert "SYN_INST" in set(with_provisional["ticket_id"])
    assert "SYN_TEST" not in set(with_provisional["ticket_id"])

    # Area filter including Unallocated
    unalloc_filtered = apply_dashboard_filters(df, areas=["Unallocated"])
    assert list(unalloc_filtered["ticket_id"]) == ["SYN_D3"]

    # Combined filters: Nov 2-4 + NO INTERNET + KAKKANAD -> SYN_D5 only
    combined = apply_dashboard_filters(
        df,
        start_date=date(2025, 11, 2),
        end_date=date(2025, 11, 4),
        categories=["NO INTERNET"],
        areas=["KAKKANAD"],
    )
    assert list(combined["ticket_id"]) == ["SYN_D5"]


def test_empty_filter_results_handled_gracefully() -> None:
    """6. Empty filter selections produce empty tables/trends and zero/None KPIs cleanly."""
    df = _hand_made_dashboard_df()
    empty_filtered = apply_dashboard_filters(df, categories=[])
    assert empty_filtered.empty

    measures = load_dashboard_measures(empty_filtered)
    assert measures.ticket_volume == 0
    assert measures.median_time_to_close_hours is None
    assert measures.p90_time_to_close_hours is None
    assert measures.open_backlog == 0
    assert measures.share_closed_within_sla is None

    ranked = build_ranked_area_table(empty_filtered)
    trend = build_daily_trend(empty_filtered)
    cat_table = build_category_breakdown_table(empty_filtered)
    assert ranked.empty
    assert trend.empty
    assert cat_table.empty


def test_ranked_table_ordering_and_kpi_parity() -> None:
    """7 & 10. Ranked table orders descending by ticket volume and matches central measures."""
    df = _hand_made_dashboard_df()
    filtered = apply_dashboard_filters(df)
    ranked = build_ranked_area_table(filtered)

    # KAKKANAD=3 (SYN_D1 4h HOME met, SYN_D2 6h BIZ breach, SYN_D5 2h BIZ met -> median=4h, SLA=66.67%)
    # EDAPPALLY=1 (SYN_D4 OPEN -> open_backlog=1, median=None, SLA=None)
    # Unallocated=1 (SYN_D3 UNKNOWN plan -> median=6h, SLA=None)
    assert list(ranked["Rank"]) == [1, 2, 3]
    assert list(ranked["Area"]) == ["KAKKANAD", "EDAPPALLY", "Unallocated"]
    assert list(ranked["Ticket Volume"]) == [3, 1, 1]
    assert list(ranked["Open Backlog"]) == [0, 1, 0]

    kakkanad = ranked.iloc[0]
    assert kakkanad["Median Time to Close (Provisional hrs)"] == pytest.approx(4.0)
    assert kakkanad["SLA Compliance (%)"] == pytest.approx(66.67)

    edappally = ranked.iloc[1]
    assert pd.isna(edappally["Median Time to Close (Provisional hrs)"])
    assert pd.isna(edappally["SLA Compliance (%)"])

    unallocated = ranked.iloc[2]
    assert unallocated["Median Time to Close (Provisional hrs)"] == pytest.approx(6.0)
    assert pd.isna(unallocated["SLA Compliance (%)"])  # UNKNOWN plan never invented SLA

    # Verify global KPI parity with compute_service_measures
    assert load_dashboard_measures(filtered) == compute_service_measures(filtered)
    # Overall filtered: 5 tickets, closed={4,6,6,2} median=5.0, SLA met={4<=24, 2<=4} of {HOME, BIZ, BIZ} = 66.67%
    summary = format_dashboard_kpi_summary(load_dashboard_measures(filtered))
    assert summary["Ticket Volume"] == "5"
    assert summary["Median Time to Close (Provisional)"] == "5.00 hrs"
    assert summary["Open Backlog"] == "1"
    assert summary["Share Closed Within Allowed Time"] == "66.7%"

    # Chart builders succeed cleanly with Golden Horizon data
    assert build_daily_trend_chart(build_daily_trend(filtered)) is not None
    assert build_area_volume_chart(ranked) is not None


def test_daily_aggregation_and_missing_dates() -> None:
    """8. Daily trend aggregates by CREATED date, sums to ticket volume, and fills gaps with 0."""
    df = _hand_made_dashboard_df()
    filtered = apply_dashboard_filters(df)
    daily = build_daily_trend(
        filtered,
        start_date=date(2025, 11, 1),
        end_date=date(2025, 11, 4),
    )

    assert list(daily["ticket_date"]) == [
        date(2025, 11, 1),
        date(2025, 11, 2),
        date(2025, 11, 3),
        date(2025, 11, 4),
    ]
    assert list(daily["ticket_volume"]) == [2, 0, 1, 2]
    assert int(daily["ticket_volume"].sum()) == load_dashboard_measures(filtered).ticket_volume


def test_missing_data_synthetic_fallback_and_privacy_guardrail(tmp_path: Path) -> None:
    """11 & 12. Missing DuckDB/Parquet uses synthetic fallback cleanly with zero PII exposure."""
    missing_db = tmp_path / "does_not_exist.duckdb"
    dataset = load_dashboard_dataset(
        missing_db,
        parquet_candidates=(tmp_path / "missing.parquet",),
        allow_synthetic_fallback=True,
    )
    assert dataset.is_synthetic is True
    assert dataset.source_mode == "synthetic"
    assert "Unallocated" in set(dataset.df["area"])
    assert "CUST_NAME" not in dataset.df.columns
    assert "PHONE" not in dataset.df.columns

    # Even if DuckDB contains raw PII columns in a non-standard table, loader strips them
    pii_db = tmp_path / "with_pii.duckdb"
    raw_df = _hand_made_dashboard_df()
    with duckdb.connect(str(pii_db)) as conn:
        conn.register("_raw", raw_df)
        conn.execute("CREATE TABLE fact_tickets AS SELECT * FROM _raw")
        conn.unregister("_raw")

    db_dataset = load_dashboard_dataset(pii_db, allow_synthetic_fallback=False)
    assert db_dataset.is_synthetic is False
    assert db_dataset.source_mode == "duckdb"
    assert "CUST_NAME" not in db_dataset.df.columns
    assert "PHONE" not in db_dataset.df.columns
    for text_val in db_dataset.df.to_numpy().ravel():
        cell_str = str(text_val)
        assert "PII Person" not in cell_str
        assert "999990000" not in cell_str


def test_streamlit_app_filters_and_navigation_update_outputs() -> None:
    """9 & 12. Changing filters in the Streamlit app updates KPIs, ranked table, and daily chart."""
    app_path = Path(__file__).resolve().parents[2] / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.query_params["view"] = "dashboard"
    at.run()

    assert not at.exception

    initial_markdown = "\n".join(m.value for m in at.markdown)
    assert "Areas ranked by ticket volume" in initial_markdown
    assert "KAKKANAD" in initial_markdown
    assert "Unallocated" in initial_markdown
    assert "PII Person" not in initial_markdown

    # Main analytical views stay uncluttered without synthetic warning banners
    assert "Synthetic Preview Mode" not in initial_markdown

    # Filter to a single area ("Unallocated") and confirm outputs update dynamically
    area_ms = at.multiselect(key="filter_areas_select")
    area_ms.set_value(["Unallocated"]).run()

    assert not at.exception
    filtered_markdown = "\n".join(m.value for m in at.markdown)
    assert "Unallocated" in filtered_markdown
    assert "KAKKANAD" not in filtered_markdown  # Filtered out of ranked table

    # Filter category too and verify combined filter updates output
    at.multiselect(key="filter_categories_select").set_value(["NO INTERNET"]).run()
    assert not at.exception

    # Reset Filters restores KAKKANAD in Overview
    at.button(key="reset_filters_btn").click().run()
    assert not at.exception
    assert "KAKKANAD" in "\n".join(m.value for m in at.markdown)

    # Switch sidebar navigation via icon-pill buttons to "Category Analysis" and "Data Information"
    at.sidebar.button(key="nav_btn_Category Analysis").click().run()
    assert not at.exception
    assert "Fault Category & Fault Group Breakdown" in "\n".join(m.value for m in at.markdown)

    at.sidebar.button(key="nav_btn_Data Information").click().run()
    assert not at.exception
    data_info_md = "\n".join(m.value for m in at.markdown)
    assert "Active Dataset & Governance Summary" in data_info_md
    assert "Synthetic Preview Dataset" in data_info_md


def test_all_seven_filter_combinations_and_missing_created_handling() -> None:
    """2, 3, 4, 5. Verify all 7 filter combinations and missing created_at/area handling."""
    df = _hand_made_dashboard_df()
    # Add a row with missing CREATED timestamp and literal 'NULL' area string
    extra = pd.DataFrame(
        [
            {
                "ticket_id": "SYN_NO_CREATED",
                "created_at": None,
                "closed_at": None,
                "issue_category": "NO INTERNET",
                "issue_raw": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "OPEN",
                "channel": "APP",
                "customer_id": "C090",
                "plan_group": "HOME",
                "ticket_month": "",
            },
            {
                "ticket_id": "SYN_NULL_AREA",
                "created_at": datetime(2025, 11, 2, 14, 0),
                "closed_at": datetime(2025, 11, 2, 16, 0),  # 2h, HOME met
                "issue_category": "WIFI ISSUE",
                "issue_raw": "WIFI ISSUE",
                "area": "NULL",
                "state": "CLOSED",
                "channel": "PHONE",
                "customer_id": "C091",
                "plan_group": "HOME",
                "ticket_month": "2025-11",
            },
        ]
    )
    combined_df = pd.concat([df, extra], ignore_index=True)

    # Missing CREATED row never leaks into any filter result
    assert "SYN_NO_CREATED" not in set(apply_dashboard_filters(combined_df)["ticket_id"])

    # Date only (Nov 2..3)
    r_date = apply_dashboard_filters(combined_df, start_date="2025-11-02", end_date="2025-11-03")
    assert sorted(r_date["ticket_id"]) == ["SYN_D3", "SYN_NULL_AREA"]

    # Category only
    r_cat = apply_dashboard_filters(combined_df, categories=["WIFI ISSUE"])
    assert list(r_cat["ticket_id"]) == ["SYN_NULL_AREA"]

    # Area only (Unallocated captures "", NULL, etc.)
    r_area = apply_dashboard_filters(combined_df, areas=["Unallocated"])
    assert sorted(r_area["ticket_id"]) == ["SYN_D3", "SYN_NULL_AREA"]

    # Date + Category
    r_dc = apply_dashboard_filters(
        combined_df,
        start_date=date(2025, 11, 1),
        end_date=date(2025, 11, 2),
        categories=["WIFI ISSUE", "NO INTERNET"],
    )
    assert sorted(r_dc["ticket_id"]) == ["SYN_D1", "SYN_D2", "SYN_NULL_AREA"]

    # Date + Area
    r_da = apply_dashboard_filters(
        combined_df,
        start_date=date(2025, 11, 1),
        end_date=date(2025, 11, 1),
        areas=["KAKKANAD"],
    )
    assert sorted(r_da["ticket_id"]) == ["SYN_D1", "SYN_D2"]

    # Category + Area
    r_ca = apply_dashboard_filters(
        combined_df,
        categories=["SLOW SPEED"],
        areas=["Unallocated"],
    )
    assert list(r_ca["ticket_id"]) == ["SYN_D3"]

    # Date + Category + Area -> all three together update KPIs, ranked table, and daily trend
    r_all = apply_dashboard_filters(
        combined_df,
        start_date=date(2025, 11, 1),
        end_date=date(2025, 11, 4),
        categories=["NO INTERNET"],
        areas=["KAKKANAD"],
    )
    assert sorted(r_all["ticket_id"]) == ["SYN_D1", "SYN_D2", "SYN_D5"]
    assert load_dashboard_measures(r_all) == compute_service_measures(r_all)
    assert list(build_ranked_area_table(r_all)["Ticket Volume"]) == [3]
    trend_all = build_daily_trend(r_all, start_date=date(2025, 11, 1), end_date=date(2025, 11, 4))
    assert list(trend_all["ticket_volume"]) == [2, 0, 0, 1]

    # Invalid string dates raise ValueError
    with pytest.raises(ValueError):
        apply_dashboard_filters(combined_df, start_date="invalid-date")
    with pytest.raises(ValueError):
        build_daily_trend(r_all, start_date=date(2025, 11, 4), end_date=date(2025, 11, 1))


def test_ranked_table_tie_breaking_and_parquet_fallback(tmp_path: Path) -> None:
    """6 & 9. Verify deterministic tie-breaking on ranked areas and Parquet fallback privacy."""
    tie_df = pd.DataFrame(
        [
            {"ticket_id": "T1", "created_at": datetime(2025, 11, 1, 9), "closed_at": datetime(2025, 11, 1, 11), "issue_category": "NO INTERNET", "area": "VYTTILA", "state": "CLOSED", "plan_group": "HOME"},
            {"ticket_id": "T2", "created_at": datetime(2025, 11, 1, 10), "closed_at": datetime(2025, 11, 1, 12), "issue_category": "NO INTERNET", "area": "VYTTILA", "state": "CLOSED", "plan_group": "HOME"},
            {"ticket_id": "T3", "created_at": datetime(2025, 11, 1, 11), "closed_at": datetime(2025, 11, 1, 13), "issue_category": "SLOW SPEED", "area": "ALUVA", "state": "CLOSED", "plan_group": "HOME"},
            {"ticket_id": "T4", "created_at": datetime(2025, 11, 1, 12), "closed_at": datetime(2025, 11, 1, 14), "issue_category": "SLOW SPEED", "area": "ALUVA", "state": "CLOSED", "plan_group": "HOME"},
            {"ticket_id": "T5", "created_at": datetime(2025, 11, 1, 13), "closed_at": None, "issue_category": "LINK DOWN", "area": None, "state": "OPEN", "plan_group": "UNKNOWN"},
        ]
    )
    ranked = build_ranked_area_table(tie_df)
    assert list(ranked["Rank"]) == [1, 2, 3]
    assert list(ranked["Area"]) == ["ALUVA", "VYTTILA", "Unallocated"]  # Tie at 2 sorted A->Z
    assert list(ranked["Ticket Volume"]) == [2, 2, 1]

    # Parquet fallback strips PII columns cleanly
    pq_path = tmp_path / "fact_tickets.parquet"
    _hand_made_dashboard_df().to_parquet(pq_path, index=False)
    pq_ds = load_dashboard_dataset(
        tmp_path / "missing.duckdb",
        parquet_candidates=(pq_path,),
        allow_synthetic_fallback=False,
    )
    assert pq_ds.source_mode == "parquet"
    assert pq_ds.is_synthetic is False
    assert "CUST_NAME" not in pq_ds.df.columns
    assert "PHONE" not in pq_ds.df.columns


def test_streamlit_checkbox_sync_date_validation_and_pages() -> None:
    """2, 3, 4, 5, 10. All Categories/Areas checkboxes stay synced, invalid dates error, all pages render."""
    app_path = Path(__file__).resolve().parents[2] / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.query_params["view"] = "dashboard"
    at.run()

    assert at.checkbox(key="all_categories_checkbox").value is True
    assert at.checkbox(key="all_areas_checkbox").value is True

    # Narrowing category selection unchecks All Categories automatically; checking it restores all
    at.multiselect(key="filter_categories_select").set_value(["NO INTERNET"]).run()
    assert at.checkbox(key="all_categories_checkbox").value is False
    at.checkbox(key="all_categories_checkbox").check().run()
    assert at.checkbox(key="all_categories_checkbox").value is True
    assert len(at.multiselect(key="filter_categories_select").value) == 6

    # Clearing areas triggers empty state cleanly without exceptions
    at.checkbox(key="all_areas_checkbox").uncheck().run()
    assert not at.exception
    assert at.multiselect(key="filter_areas_select").value == []
    assert any("No tickets match" in info.value for info in at.info)

    # Reset restores all areas and checkboxes
    at.button(key="reset_filters_btn").click().run()
    assert at.checkbox(key="all_areas_checkbox").value is True
    assert len(at.multiselect(key="filter_areas_select").value) == 8

    # Invalid date range surfaces explicit error and suppresses chart/table rendering
    at.date_input(key="filter_start_date").set_value(date(2026, 10, 20)).run()
    at.date_input(key="filter_end_date").set_value(date(2026, 10, 10)).run()
    assert not at.exception
    assert any("Invalid date range" in err.value for err in at.error)

    # Valid narrowed single-day date range updates metrics cleanly
    at.button(key="reset_filters_btn").click().run()
    at.date_input(key="filter_start_date").set_value(date(2026, 10, 5)).run()
    at.date_input(key="filter_end_date").set_value(date(2026, 10, 5)).run()
    assert not at.exception
    assert not at.error

    # Remaining navigation pages render without errors
    for nav_key in ("nav_btn_Ticket Analytics", "nav_btn_Area Performance", "nav_btn_Daily Trends"):
        at.sidebar.button(key=nav_key).click().run()
        assert not at.exception
