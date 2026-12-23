"""Unit tests for centralized Week 3 service measures and consumers (synthetic fixtures only)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from civicpulse.analytics.measures import (
    PROVISIONAL_TIME_TO_CLOSE_LABEL,
    compute_median_time_to_close,
    compute_open_backlog,
    compute_p90_time_to_close,
    compute_service_measures,
    compute_share_closed_within_sla,
    compute_ticket_volume,
)
from civicpulse.analytics.report import (
    format_service_report_markdown,
    generate_service_report_data,
    main as report_main,
    write_service_report,
)
from civicpulse.dashboard.app import (
    format_dashboard_kpi_summary,
    load_dashboard_measures,
)


def _hand_calculated_seven_ticket_df() -> pd.DataFrame:
    """
    Seven-ticket synthetic dataset with manually verified expected answers:
    1. SYN_M1: HOME, 2.0h -> within 24h SLA
    2. SYN_M2: BUSINESS, 4.0h (boundary) -> within 4h SLA
    3. SYN_M3: BUSINESS, 6.0h -> SLA breached
    4. SYN_M4: HOME, 24.0h (boundary) -> within 24h SLA
    5. SYN_M5: UNKNOWN, 30.0h -> closed, excluded from SLA denominator
    6. SYN_M6: HOME, OPEN -> open backlog
    7. SYN_M7: BUSINESS, AWAITING CUSTOMER -> open backlog

    Expected answers:
    - ticket_volume = 7
    - closed durations = [2.0, 4.0, 6.0, 24.0, 30.0] -> median = 6.0h
    - P90 (continuous linear interp: idx = 0.90 * 4 = 3.6 -> 24.0 + 0.6 * 6.0) = 27.6h
    - open_backlog = 2
    - share_closed_within_sla = 3 / 4 * 100 = 75.0%
    """
    return pd.DataFrame(
        [
            {
                "ticket_id": "SYN_M1",
                "created_at": datetime(2025, 11, 1, 8, 0),
                "closed_at": datetime(2025, 11, 1, 10, 0),
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_M2",
                "created_at": datetime(2025, 11, 2, 9, 0),
                "closed_at": datetime(2025, 11, 2, 13, 0),
                "issue_category": "LINK DOWN",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
            {
                "ticket_id": "SYN_M3",
                "created_at": datetime(2025, 11, 3, 9, 0),
                "closed_at": datetime(2025, 11, 3, 15, 0),
                "issue_category": "ONT FAULT",
                "area": "EDAPPALLY",
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
            {
                "ticket_id": "SYN_M4",
                "created_at": datetime(2025, 11, 4, 0, 0),
                "closed_at": datetime(2025, 11, 5, 0, 0),
                "issue_category": "SLOW SPEED",
                "area": "ALUVA",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_M5",
                "created_at": datetime(2025, 11, 5, 0, 0),
                "closed_at": datetime(2025, 11, 6, 6, 0),
                "issue_category": "WIFI ISSUE",
                "area": "Unallocated",
                "state": "CLOSED",
                "plan_group": "UNKNOWN",
            },
            {
                "ticket_id": "SYN_M6",
                "created_at": datetime(2025, 11, 6, 10, 0),
                "closed_at": None,
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "OPEN",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_M7",
                "created_at": datetime(2025, 11, 7, 11, 0),
                "closed_at": None,
                "issue_category": "FREQUENT DISCONNECTION",
                "area": "ALUVA",
                "state": "AWAITING CUSTOMER",
                "plan_group": "BUSINESS",
            },
        ]
    )


def test_hand_calculated_seven_ticket_dataset_dataframe_and_duckdb(tmp_path: Path) -> None:
    """Verify all five centralized measures against manually calculated answers."""
    df = _hand_calculated_seven_ticket_df()

    # Check unified entry point on DataFrame
    measures = compute_service_measures(df)
    assert measures.ticket_volume == 7
    assert measures.closed_ticket_count == 5
    assert measures.median_time_to_close_hours == pytest.approx(6.0)
    assert measures.p90_time_to_close_hours == pytest.approx(27.6)
    assert measures.open_backlog == 2
    assert measures.sla_eligible_closed_count == 4
    assert measures.sla_met_count == 3
    assert measures.unknown_plan_closed_count == 1
    assert measures.awaiting_customer_count == 1
    assert measures.share_closed_within_sla == pytest.approx(75.0)
    assert measures.time_to_close_basis == PROVISIONAL_TIME_TO_CLOSE_LABEL

    # Check individual public functions match unified result
    assert compute_ticket_volume(df) == 7
    assert compute_median_time_to_close(df) == pytest.approx(6.0)
    assert compute_p90_time_to_close(df) == pytest.approx(27.6)
    assert compute_open_backlog(df) == 2
    assert compute_share_closed_within_sla(df) == pytest.approx(75.0)

    # Check parity when stored in DuckDB (tickets_clean and fact_tickets tables)
    db_path = tmp_path / "measures_test.duckdb"
    with duckdb.connect(str(db_path)) as conn:
        conn.register("_seed_df", df)
        conn.execute("CREATE TABLE tickets_clean AS SELECT * FROM _seed_df")
        conn.execute("CREATE TABLE fact_tickets AS SELECT * FROM _seed_df")
        conn.unregister("_seed_df")

    db_measures = compute_service_measures(db_path)
    assert db_measures == measures


def test_empty_dataset_returns_zero_counts_and_none_rates() -> None:
    """Empty datasets must safely return 0 counts and None for quantile/share measures."""
    empty_df = pd.DataFrame(
        columns=["ticket_id", "created_at", "closed_at", "issue_category", "area", "state", "plan_group"]
    )
    res = compute_service_measures(empty_df)
    assert res.ticket_volume == 0
    assert res.open_backlog == 0
    assert res.closed_ticket_count == 0
    assert res.median_time_to_close_hours is None
    assert res.p90_time_to_close_hours is None
    assert res.share_closed_within_sla is None


def test_missing_timestamps_and_negative_durations_are_handled_safely() -> None:
    """Missing created_at, missing closed_at on CLOSED rows, and negative durations behave safely."""
    df = pd.DataFrame(
        [
            # Valid closed HOME ticket (10h)
            {
                "ticket_id": "SYN_OK",
                "created_at": datetime(2025, 11, 1, 10, 0),
                "closed_at": datetime(2025, 11, 1, 20, 0),
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Missing created_at -> excluded from period volume, durations, and backlog
            {
                "ticket_id": "SYN_NO_CREATED",
                "created_at": None,
                "closed_at": datetime(2025, 11, 2, 12, 0),
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # CLOSED state with missing closed_at -> counted in volume, excluded from durations, SLA, and backlog
            {
                "ticket_id": "SYN_CLOSED_MISSING_TS",
                "created_at": datetime(2025, 11, 2, 10, 0),
                "closed_at": None,
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Negative duration (closed_at < created_at) -> counted in volume, excluded from durations, SLA, and backlog
            {
                "ticket_id": "SYN_NEGATIVE",
                "created_at": datetime(2025, 11, 3, 12, 0),
                "closed_at": datetime(2025, 11, 3, 8, 0),
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Open ticket with stray closed_at -> must NOT enter closed durations or SLA
            {
                "ticket_id": "SYN_OPEN_STRAY_CLOSE",
                "created_at": datetime(2025, 11, 4, 9, 0),
                "closed_at": datetime(2025, 11, 4, 10, 0),
                "issue_category": "NO INTERNET",
                "area": "KAKKANAD",
                "state": "OPEN",
                "plan_group": "BUSINESS",
            },
        ]
    )

    res = compute_service_measures(df)
    assert res.ticket_volume == 4  # SYN_NO_CREATED excluded
    assert res.closed_ticket_count == 1  # only SYN_OK
    assert res.median_time_to_close_hours == pytest.approx(10.0)
    assert res.p90_time_to_close_hours == pytest.approx(10.0)
    assert res.share_closed_within_sla == pytest.approx(100.0)
    assert res.open_backlog == 0


def test_unknown_and_missing_plans_do_not_default_to_home_or_business() -> None:
    """UNKNOWN, blank, or missing plans must enter time-to-close but be excluded from SLA denominator."""
    df = pd.DataFrame(
        [
            # 10h UNKNOWN plan: would pass 24h if defaulted to HOME, must NOT be included in SLA denominator
            {
                "ticket_id": "SYN_UNK_1",
                "created_at": datetime(2025, 11, 1, 0, 0),
                "closed_at": datetime(2025, 11, 1, 10, 0),
                "state": "CLOSED",
                "plan_group": "UNKNOWN",
            },
            # 2h blank plan: excluded from SLA denominator
            {
                "ticket_id": "SYN_UNK_2",
                "created_at": datetime(2025, 11, 2, 0, 0),
                "closed_at": datetime(2025, 11, 2, 2, 0),
                "state": "CLOSED",
                "plan_group": "",
            },
            # 5h None plan: excluded from SLA denominator
            {
                "ticket_id": "SYN_UNK_3",
                "created_at": datetime(2025, 11, 3, 0, 0),
                "closed_at": datetime(2025, 11, 3, 5, 0),
                "state": "CLOSED",
                "plan_group": None,
            },
        ]
    )

    res = compute_service_measures(df)
    assert res.ticket_volume == 3
    assert res.closed_ticket_count == 3
    assert res.median_time_to_close_hours == pytest.approx(5.0)
    assert res.sla_eligible_closed_count == 0
    assert res.unknown_plan_closed_count == 3
    assert res.share_closed_within_sla is None


def test_sla_exact_boundaries_four_and_twenty_four_hours() -> None:
    """Exact 4.0h BUSINESS and 24.0h HOME meet SLA; 4.02h and 24.02h breach SLA."""
    df = pd.DataFrame(
        [
            {
                "ticket_id": "SYN_BIZ_PASS",
                "created_at": datetime(2025, 11, 1, 10, 0),
                "closed_at": datetime(2025, 11, 1, 14, 0),  # exactly 4.0h
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
            {
                "ticket_id": "SYN_BIZ_FAIL",
                "created_at": datetime(2025, 11, 2, 10, 0),
                "closed_at": datetime(2025, 11, 2, 14, 1),  # 4h 1m > 4.0h
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
            {
                "ticket_id": "SYN_HOME_PASS",
                "created_at": datetime(2025, 11, 3, 10, 0),
                "closed_at": datetime(2025, 11, 4, 10, 0),  # exactly 24.0h
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_HOME_FAIL",
                "created_at": datetime(2025, 11, 5, 10, 0),
                "closed_at": datetime(2025, 11, 6, 10, 1),  # 24h 1m > 24.0h
                "state": "CLOSED",
                "plan_group": "HOME",
            },
        ]
    )

    res = compute_service_measures(df)
    assert res.sla_eligible_closed_count == 4
    assert res.sla_met_count == 2
    assert res.share_closed_within_sla == pytest.approx(50.0)


def test_reporting_period_and_backlog_cutoff_boundaries() -> None:
    """Volume/time-to-close filter to [start_date, end_date]; backlog evaluates point-in-time at cutoff."""
    df = pd.DataFrame(
        [
            # Created BEFORE start_date, closed AFTER Nov 4 cutoff -> excluded from Nov 2..4 volume, INCLUDED in Nov 4 backlog
            {
                "ticket_id": "SYN_PRE_OPEN_AT_CUTOFF",
                "created_at": datetime(2025, 11, 1, 9, 0),
                "closed_at": datetime(2025, 11, 6, 9, 0),
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Created & closed inside Nov 2..4 (3.0h)
            {
                "ticket_id": "SYN_IN_PERIOD_CLOSED",
                "created_at": datetime(2025, 11, 2, 10, 0),
                "closed_at": datetime(2025, 11, 2, 13, 0),
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
            # Created on Nov 4 end boundary (23:30), still open -> INCLUDED in volume and Nov 4 backlog
            {
                "ticket_id": "SYN_END_DAY_OPEN",
                "created_at": datetime(2025, 11, 4, 23, 30),
                "closed_at": None,
                "state": "OPEN",
                "plan_group": "HOME",
            },
            # Created AFTER Nov 4 cutoff -> excluded from volume and excluded from Nov 4 backlog
            {
                "ticket_id": "SYN_AFTER_CUTOFF",
                "created_at": datetime(2025, 11, 5, 0, 0),
                "closed_at": None,
                "state": "OPEN",
                "plan_group": "HOME",
            },
        ]
    )

    res = compute_service_measures(
        df,
        start_date=date(2025, 11, 2),
        end_date=date(2025, 11, 4),
    )
    assert res.ticket_volume == 2  # SYN_IN_PERIOD_CLOSED + SYN_END_DAY_OPEN
    assert res.closed_ticket_count == 1
    assert res.median_time_to_close_hours == pytest.approx(3.0)
    assert res.p90_time_to_close_hours == pytest.approx(3.0)
    assert res.share_closed_within_sla == pytest.approx(100.0)
    assert res.open_backlog == 2  # SYN_PRE_OPEN_AT_CUTOFF + SYN_END_DAY_OPEN


def test_duplicate_ticket_ids_and_non_ticket_categories_are_excluded() -> None:
    """Duplicate ticket_ids count once and TEST/INSTALLATION/BILLING non-tickets are excluded."""
    df = pd.DataFrame(
        [
            {
                "ticket_id": "SYN_DUP_1",
                "created_at": datetime(2025, 11, 1, 10, 0),
                "closed_at": datetime(2025, 11, 1, 12, 0),
                "issue_category": "NO INTERNET",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Duplicate of SYN_DUP_1 -> must not double count
            {
                "ticket_id": "SYN_DUP_1",
                "created_at": datetime(2025, 11, 1, 10, 0),
                "closed_at": datetime(2025, 11, 1, 12, 0),
                "issue_category": "NO INTERNET",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_TEST",
                "created_at": datetime(2025, 11, 2, 10, 0),
                "closed_at": None,
                "issue_category": "TEST",
                "state": "OPEN",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_INST",
                "created_at": datetime(2025, 11, 2, 11, 0),
                "closed_at": datetime(2025, 11, 2, 12, 0),
                "issue_category": "INSTALLATION",
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_BILL",
                "created_at": datetime(2025, 11, 2, 12, 0),
                "closed_at": datetime(2025, 11, 2, 13, 0),
                "issue_category": "BILLING",
                "state": "CLOSED",
                "plan_group": "BUSINESS",
            },
        ]
    )

    res_default = compute_service_measures(df)
    assert res_default.provisional_exclusions_applied is True
    assert res_default.ticket_volume == 1
    assert res_default.closed_ticket_count == 1
    assert res_default.open_backlog == 0
    assert res_default.median_time_to_close_hours == pytest.approx(2.0)

    # With provisional INSTALLATION/BILLING exclusions disabled, TEST remains excluded while
    # INSTALLATION (1.0h HOME) and BILLING (1.0h BUSINESS) enter all metrics cleanly.
    res_with_provisional = compute_service_measures(df, exclude_provisional_categories=False)
    assert res_with_provisional.provisional_exclusions_applied is False
    assert res_with_provisional.ticket_volume == 3
    assert res_with_provisional.closed_ticket_count == 3
    assert res_with_provisional.open_backlog == 0  # SYN_TEST is still excluded
    assert res_with_provisional.median_time_to_close_hours == pytest.approx(1.0)
    assert res_with_provisional.share_closed_within_sla == pytest.approx(100.0)
    assert compute_ticket_volume(df, exclude_provisional_categories=False) == 3


def test_missing_state_with_missing_closure_not_auto_classified_as_open() -> None:
    """Missing/NULL state with missing closed_at is surfaced separately rather than auto-counted as open."""
    df = pd.DataFrame(
        [
            # Confirmed open states with missing closed_at -> counted in open_backlog
            {
                "ticket_id": "SYN_OPEN_1",
                "created_at": datetime(2025, 11, 1, 9, 0),
                "closed_at": None,
                "state": "OPEN",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_AWAIT_1",
                "created_at": datetime(2025, 11, 2, 9, 0),
                "closed_at": None,
                "state": "AWAITING CUSTOMER",
                "plan_group": "BUSINESS",
            },
            # CLOSED with missing closed_at -> neither open backlog nor missing-state unclosed
            {
                "ticket_id": "SYN_CLOSED_NO_TS",
                "created_at": datetime(2025, 11, 2, 10, 0),
                "closed_at": None,
                "state": "CLOSED",
                "plan_group": "HOME",
            },
            # Missing / blank / unrecognized state with missing closed_at -> NOT auto-classified as open
            {
                "ticket_id": "SYN_NULL_STATE",
                "created_at": datetime(2025, 11, 3, 9, 0),
                "closed_at": None,
                "state": None,
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_BLANK_STATE",
                "created_at": datetime(2025, 11, 3, 10, 0),
                "closed_at": None,
                "state": "   ",
                "plan_group": "HOME",
            },
            {
                "ticket_id": "SYN_UNK_STATE",
                "created_at": datetime(2025, 11, 3, 11, 0),
                "closed_at": None,
                "state": "PENDING_REVIEW",
                "plan_group": "HOME",
            },
            # Missing state but valid closed_at on Nov 6 -> open at Nov 4 cutoff, closed overall
            {
                "ticket_id": "SYN_NULL_STATE_CLOSED_NOV6",
                "created_at": datetime(2025, 11, 1, 8, 0),
                "closed_at": datetime(2025, 11, 6, 8, 0),
                "state": None,
                "plan_group": "HOME",
            },
        ]
    )

    default_res = compute_service_measures(df)
    assert default_res.ticket_volume == 7
    assert default_res.open_backlog == 2  # SYN_OPEN_1 + SYN_AWAIT_1 only
    assert default_res.missing_state_unclosed_count == 3  # NULL, blank, PENDING_REVIEW
    assert compute_open_backlog(df) == 2

    # Sensitivity check explicitly including missing-state unclosed records
    assert compute_open_backlog(df, include_missing_state=True) == 5

    # Point-in-time cutoff on Nov 4 includes SYN_NULL_STATE_CLOSED_NOV6 (closed_at > cutoff)
    cutoff_res = compute_service_measures(df, as_of="2025-11-04")
    assert cutoff_res.open_backlog == 3
    assert cutoff_res.missing_state_unclosed_count == 3


def test_input_validation_errors(tmp_path: Path) -> None:
    """Invalid date ranges, missing columns, and missing DuckDB paths raise clear errors."""
    df = _hand_calculated_seven_ticket_df()
    with pytest.raises(ValueError, match="start_date"):
        compute_service_measures(df, start_date="2025-11-10", end_date="2025-11-01")

    with pytest.raises(ValueError, match="missing required columns"):
        compute_service_measures(pd.DataFrame([{"ticket_id": "SYN_1"}]))

    with pytest.raises(FileNotFoundError):
        compute_service_measures(tmp_path / "missing.duckdb")


def test_dashboard_and_report_consumers_use_central_measures(tmp_path: Path) -> None:
    """Verify both dashboard and report consumers return identical centralized results."""
    df = _hand_calculated_seven_ticket_df()
    db_path = tmp_path / "civicpulse.duckdb"
    with duckdb.connect(str(db_path)) as conn:
        conn.register("_seed_df", df)
        conn.execute("CREATE TABLE fact_tickets AS SELECT * FROM _seed_df")
        conn.unregister("_seed_df")

    central = compute_service_measures(db_path)
    dash_measures = load_dashboard_measures(db_path)
    dash_cards = format_dashboard_kpi_summary(dash_measures)

    assert dash_measures == central
    assert dash_cards == {
        "Ticket Volume": "7",
        "Median Time to Close (Provisional)": "6.00 hrs",
        "P90 Time to Close (Provisional)": "27.60 hrs",
        "Open Backlog": "2",
        "Share Closed Within Allowed Time": "75.0%",
    }

    report_path = tmp_path / "service_measures_report.md"
    report_measures, written_path = write_service_report(db_path, output_path=report_path)
    assert written_path == report_path
    assert report_measures == central
    assert generate_service_report_data(db_path) == central

    md = report_path.read_text(encoding="utf-8")
    assert md == format_service_report_markdown(central)
    assert "| **Ticket Volume** | 7 |" in md
    assert "| **Median Time to Close** | 6.00 hours |" in md
    assert "| **90th Percentile Time to Close** | 27.60 hours |" in md
    assert "| **Open Backlog** | 2 |" in md
    assert "| **Share Closed Within Allowed Time** | 75.00% |" in md
    assert PROVISIONAL_TIME_TO_CLOSE_LABEL in md

    cli_report = tmp_path / "cli_report.md"
    assert report_main(["--db", str(db_path), "--output", str(cli_report)]) == 0
    assert cli_report.read_text(encoding="utf-8") == md
