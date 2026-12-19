"""Integration tests for twelve-month ingestion orchestration (synthetic fixtures only)."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.ingestion.loader import get_table_row_counts
from civicpulse.ingestion.orchestrator import (
    EXPECTED_REPORTING_MONTHS,
    MonthlyFileSpec,
    ingest_twelve_months,
    main as orchestrator_main,
)


def _make_ticket_row(
    ticket_id: str,
    created: str,
    closed: str = "",
    issue: str = "NO INTERNET",
    area: str = "KAKKANAD",
    state: str = "CLOSED",
    via: str = "APP",
    cust_id: str = "C10001",
    plan: str = "HOME",
) -> dict[str, str]:
    return {
        "TICKET_ID": ticket_id,
        "CREATED": created,
        "CLOSED": closed,
        "ISSUE": issue,
        "AREA": area,
        "STATE": state,
        "VIA": via,
        "CUST_NAME": "Synthetic Customer",
        "PHONE": "9000000000",
        "CUST_ID": cust_id,
        "PLAN": plan,
    }


def _create_twelve_month_fixtures(
    raw_dir: Path,
    include_quarantine_rows: bool = True,
) -> list[Path]:
    """Generate 12 synthetic monthly CSVs covering 2025-11 through 2026-10."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []

    for idx, ym in enumerate(EXPECTED_REPORTING_MONTHS, start=1):
        year, month = ym.split("-")
        rows = [
            _make_ticket_row(
                ticket_id=f"SYN_{year}{month}_01",
                created=f"10-{month}-{year} 09:30",
                closed=f"10-{month}-{year} 13:45",
                issue="NO INTERNET",
                area="EDAPPALLY",
                state="CLOSED",
                via="PHONE",
                cust_id=f"C{1000 + idx}",
                plan="HOME",
            ),
            _make_ticket_row(
                ticket_id=f"SYN_{year}{month}_02",
                created=f"15-{month}-{year} 11:00",
                closed="",
                issue="LINK DOWN",
                area="",
                state="OPEN",
                via="APP",
                cust_id=f"C{2000 + idx}",
                plan="BIZ",
            ),
        ]
        if include_quarantine_rows and idx % 3 == 0:
            rows.append(
                _make_ticket_row(
                    ticket_id=f"SYN_{year}{month}_Q1",
                    created=f"18-{month}-{year} 14:00",
                    closed="",
                    issue="BILLING",
                    area="KALOOR",
                    state="CLOSED",
                    via="APP",
                    cust_id=f"C{3000 + idx}",
                    plan="HOME",
                )
            )
        if include_quarantine_rows and idx % 4 == 0:
            rows.append(
                _make_ticket_row(
                    ticket_id=f"SYN_{year}{month}_Q2",
                    created="invalid-ts",
                    closed="",
                    issue="NO INTERNET",
                    area="ALUVA",
                    state="OPEN",
                    via="PHONE",
                    cust_id=f"C{4000 + idx}",
                    plan="HOME",
                )
            )

        csv_path = raw_dir / f"TB_tickets_{year}_{month}.csv"
        pd.DataFrame(rows).to_csv(csv_path, index=False)
        files.append(csv_path)

    return files


def _snapshot_business_tables(db_path: Path) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    with duckdb.connect(str(db_path), read_only=True) as conn:
        clean_rows = conn.execute(
            """
            SELECT ticket_id, created_at, closed_at, issue_category, issue_raw,
                   area, state, channel, customer_id, plan_group, plan_raw,
                   ticket_month, source_file
            FROM tickets_clean
            ORDER BY ticket_id
            """
        ).fetchall()
        quarantine_rows = conn.execute(
            """
            SELECT quarantine_id, source_file, row_number, ticket_id,
                   created_raw, closed_raw, issue_raw, area_raw, state_raw, reason_code
            FROM tickets_quarantine
            ORDER BY quarantine_id
            """
        ).fetchall()
    return clean_rows, quarantine_rows


def test_a_arbitrary_order_forward_vs_reverse_produces_equivalent_records(tmp_path: Path) -> None:
    """Test A: Loading 12 months in forward vs reverse order yields equivalent business records."""
    raw_dir = tmp_path / "raw"
    forward_files = _create_twelve_month_fixtures(raw_dir)
    reverse_files = list(reversed(forward_files))

    fwd_db = tmp_path / "fwd" / "civicpulse.duckdb"
    rev_db = tmp_path / "rev" / "civicpulse.duckdb"

    fwd_summary = ingest_twelve_months(
        files=forward_files,
        db_path=fwd_db,
        processed_dir=tmp_path / "fwd" / "processed",
        quarantine_dir=tmp_path / "fwd" / "quarantine",
    )
    rev_summary = ingest_twelve_months(
        files=reverse_files,
        db_path=rev_db,
        processed_dir=tmp_path / "rev" / "processed",
        quarantine_dir=tmp_path / "rev" / "quarantine",
    )

    assert len(fwd_summary.months_succeeded) == 12
    assert len(rev_summary.months_succeeded) == 12
    assert fwd_summary.missing_reporting_months == ()
    assert rev_summary.missing_reporting_months == ()
    assert fwd_summary.total_clean_rows_in_db == rev_summary.total_clean_rows_in_db == 24
    assert fwd_summary.total_quarantine_rows_in_db == rev_summary.total_quarantine_rows_in_db == 7

    assert _snapshot_business_tables(fwd_db) == _snapshot_business_tables(rev_db)


def test_b_repeat_loading_same_month_creates_no_duplicate_business_records(tmp_path: Path) -> None:
    """Test B: Re-running the same month (default skip and explicit reload) creates zero duplicates."""
    files = _create_twelve_month_fixtures(tmp_path / "raw")[:2]
    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    first = ingest_twelve_months(
        files=[files[0]],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )
    second_skip = ingest_twelve_months(
        files=[files[0]],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        allow_reprocess=False,
    )
    third_reload = ingest_twelve_months(
        files=[files[0]],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        allow_reprocess=True,
    )

    assert first.months_succeeded == ("2025-11",)
    assert second_skip.months_skipped_already_loaded == ("2025-11",)
    assert second_skip.total_clean_rows_in_db == first.total_clean_rows_in_db
    assert third_reload.months_reloaded == ("2025-11",)
    assert third_reload.total_clean_rows_in_db == first.total_clean_rows_in_db
    assert get_table_row_counts(db_path=db_path) == (2, 0)


def test_c_duplicate_month_inputs_are_handled_safely_and_transparently(tmp_path: Path) -> None:
    """Test C: Duplicate monthly inputs in a batch are detected via data fields and skipped cleanly."""
    raw_dir = tmp_path / "raw"
    files = _create_twelve_month_fixtures(raw_dir)[:2]

    # Second file for 2025-11 with an arbitrary non-standard filename; month inferred from CREATED.
    dup_nov_path = raw_dir / "november_resend_export.csv"
    pd.DataFrame(
        [
            _make_ticket_row(
                ticket_id="SYN_202511_DUP_99",
                created="12-11-2025 16:00",
                closed="12-11-2025 18:00",
            )
        ]
    ).to_csv(dup_nov_path, index=False)

    db_path = tmp_path / "civicpulse.duckdb"
    summary = ingest_twelve_months(
        files=[files[0], dup_nov_path, files[1]],
        db_path=db_path,
        processed_dir=tmp_path / "processed",
        quarantine_dir=tmp_path / "quarantine",
    )

    assert summary.months_succeeded == ("2025-11", "2025-12")
    assert summary.months_skipped_duplicate == ("2025-11",)
    assert summary.total_clean_rows_in_db == 4

    with duckdb.connect(str(db_path), read_only=True) as conn:
        dup_ticket_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM tickets_clean WHERE ticket_id = 'SYN_202511_DUP_99'"
            ).fetchone()[0]
        )
    assert dup_ticket_count == 0


def test_d_row_reconciliation_holds_for_every_loaded_file(tmp_path: Path) -> None:
    """Test D: For every file, rows_read == rows_loaded + rows_set_aside across all 12 months."""
    files = _create_twelve_month_fixtures(tmp_path / "raw", include_quarantine_rows=True)
    db_path = tmp_path / "civicpulse.duckdb"

    summary = ingest_twelve_months(
        files=files,
        db_path=db_path,
        processed_dir=tmp_path / "processed",
        quarantine_dir=tmp_path / "quarantine",
    )

    assert len(summary.results) == 12
    for res in summary.results:
        assert res.status == "SUCCESS"
        assert res.rows_read == res.rows_loaded + res.rows_set_aside

    assert summary.total_rows_read == summary.total_rows_loaded + summary.total_rows_set_aside
    assert summary.total_rows_loaded == summary.total_clean_rows_in_db
    assert summary.total_rows_set_aside == summary.total_quarantine_rows_in_db


def test_e_duplicate_business_keys_across_different_monthly_files(tmp_path: Path) -> None:
    """Test E: Primary key uniqueness on ticket_id is preserved across different monthly files."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nov_file = raw_dir / "TB_tickets_2025_11.csv"
    dec_file = raw_dir / "TB_tickets_2025_12.csv"

    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_001", "29-11-2025 10:00", state="OPEN"),
            _make_ticket_row("SYN_NOV_ONLY", "25-11-2025 11:00"),
        ]
    ).to_csv(nov_file, index=False)
    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_001", "01-12-2025 10:00", "01-12-2025 12:00", state="CLOSED"),
            _make_ticket_row("SYN_DEC_ONLY", "05-12-2025 11:00"),
        ]
    ).to_csv(dec_file, index=False)

    fwd_db = tmp_path / "fwd.duckdb"
    rev_db = tmp_path / "rev.duckdb"

    fwd_summary = ingest_twelve_months(
        files=[nov_file, dec_file],
        db_path=fwd_db,
        processed_dir=tmp_path / "fwd_p",
        quarantine_dir=tmp_path / "fwd_q",
    )
    rev_summary = ingest_twelve_months(
        files=[dec_file, nov_file],
        db_path=rev_db,
        processed_dir=tmp_path / "rev_p",
        quarantine_dir=tmp_path / "rev_q",
    )

    assert fwd_summary.cross_file_duplicate_keys_overwritten == 1
    assert rev_summary.cross_file_duplicate_keys_overwritten == 1
    assert _snapshot_business_tables(fwd_db) == _snapshot_business_tables(rev_db)

    with duckdb.connect(str(fwd_db), read_only=True) as conn:
        total_rows, distinct_keys = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT ticket_id) FROM tickets_clean"
        ).fetchone()
        shared_state = conn.execute(
            "SELECT state FROM tickets_clean WHERE ticket_id = 'SYN_SHARED_001'"
        ).fetchone()[0]

    assert total_rows == distinct_keys == 3
    assert shared_state == "CLOSED"


def test_f_run_log_represents_success_failure_and_repeat_attempts_consistently(tmp_path: Path) -> None:
    """Test F: run_log and orchestration_run_log reflect successes, failures, and repeat attempts."""
    raw_dir = tmp_path / "raw"
    files = _create_twelve_month_fixtures(raw_dir)[:2]

    bad_jan = raw_dir / "TB_tickets_2026_01.csv"
    pd.DataFrame([{"WRONG_COL": "value"}]).to_csv(bad_jan, index=False)

    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    first_summary = ingest_twelve_months(
        files=[files[0], files[1], bad_jan],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )
    repeat_summary = ingest_twelve_months(
        files=[files[0]],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )

    assert first_summary.months_succeeded == ("2025-11", "2025-12")
    assert first_summary.months_failed == ("2026-01",)
    assert repeat_summary.months_skipped_already_loaded == ("2025-11",)

    with duckdb.connect(str(db_path), read_only=True) as conn:
        run_log_rows = conn.execute(
            "SELECT run_id, source_file, rows_read, rows_loaded, rows_set_aside FROM run_log ORDER BY source_file"
        ).fetchall()
        orch_rows = conn.execute(
            """
            SELECT reporting_month, source_file, status, run_id, error_message
            FROM orchestration_run_log
            ORDER BY recorded_at ASC
            """
        ).fetchall()

    # Existing run_log only holds the 2 committed ingest_month_file runs.
    assert len(run_log_rows) == 2
    run_ids_in_loader_log = {row[0] for row in run_log_rows}

    statuses_by_month = [(r[0], r[2], r[3], r[4]) for r in orch_rows]
    assert any(
        m == "2026-01"
        and st == "FAILED"
        and rid is None
        and err is not None
        and "Missing required raw columns" in err
        for m, st, rid, err in statuses_by_month
    )
    assert any(
        m == "2025-11" and st == "SUCCESS" and rid in run_ids_in_loader_log
        for m, st, rid, _ in statuses_by_month
    )
    assert any(
        m == "2025-12" and st == "SUCCESS" and rid in run_ids_in_loader_log
        for m, st, rid, _ in statuses_by_month
    )
    assert any(
        m == "2025-11" and st == "SKIPPED_ALREADY_LOADED" and rid is None
        for m, st, rid, _ in statuses_by_month
    )


def test_g_failure_recovery_does_not_corrupt_prior_months_or_mark_failed_complete(tmp_path: Path) -> None:
    """Test G: A failed month leaves loaded months intact and can recover cleanly on retry."""
    raw_dir = tmp_path / "raw"
    files = _create_twelve_month_fixtures(raw_dir)[:3]
    dec_file = files[1]

    # Corrupt December file (empty 0-byte file) while Nov and Jan are valid.
    dec_file.write_text("", encoding="utf-8")

    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    failed_run = ingest_twelve_months(
        files=files,
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )
    assert failed_run.months_succeeded == ("2025-11", "2026-01")
    assert failed_run.months_failed == ("2025-12",)
    assert "2025-12" in failed_run.missing_reporting_months
    assert get_table_row_counts(db_path=db_path) == (4, 1)

    # Restore valid December export (e.g., non-standard name passed with explicit MonthlyFileSpec).
    recovered_dec = raw_dir / "december_fixed.csv"
    pd.DataFrame(
        [
            _make_ticket_row("SYN_202512_01", "10-12-2025 09:30", "10-12-2025 13:45"),
            _make_ticket_row("SYN_202512_02", "15-12-2025 11:00", ""),
        ]
    ).to_csv(recovered_dec, index=False)

    recovery_run = ingest_twelve_months(
        files=[
            files[0],
            MonthlyFileSpec(path=recovered_dec, reporting_month="2025-12"),
            files[2],
        ],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )

    assert recovery_run.months_skipped_already_loaded == ("2025-11", "2026-01")
    assert recovery_run.months_succeeded == ("2025-12",)
    assert recovery_run.months_failed == ()
    assert get_table_row_counts(db_path=db_path) == (6, 1)


def test_cli_entrypoint_executes_twelve_month_batch_and_returns_zero(tmp_path: Path) -> None:
    """Verify CLI batch entrypoint executes 12 synthetic files and returns exit code 0."""
    raw_dir = tmp_path / "raw"
    _create_twelve_month_fixtures(raw_dir)

    exit_code = orchestrator_main(
        [
            "--all-dir",
            str(raw_dir),
            "--db",
            str(tmp_path / "cli.duckdb"),
            "--processed-dir",
            str(tmp_path / "processed"),
            "--quarantine-dir",
            str(tmp_path / "quarantine"),
        ]
    )
    assert exit_code == 0
