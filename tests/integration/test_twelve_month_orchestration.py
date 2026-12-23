"""Integration tests for twelve-month ingestion orchestration (synthetic fixtures only)."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import pytest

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


def _snapshot_business_tables(
    db_path: Path,
) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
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


def _per_month_counts(db_path: Path) -> list[tuple[str, int]]:
    with duckdb.connect(str(db_path), read_only=True) as conn:
        return [
            (str(month), int(cnt))
            for month, cnt in conn.execute(
                """
                SELECT ticket_month, COUNT(*)
                FROM tickets_clean
                GROUP BY ticket_month
                ORDER BY ticket_month
                """
            ).fetchall()
        ]


def test_a_twelve_months_and_forward_vs_reverse_equivalence(tmp_path: Path) -> None:
    """Criteria A, B, C: 12 months represented once; forward == reverse; zero duplicate keys."""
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

    # Criterion A: all 12 months represented once in summary, clean table, run_log, and orchestration_run_log
    assert fwd_summary.months_succeeded == EXPECTED_REPORTING_MONTHS
    assert rev_summary.months_succeeded == EXPECTED_REPORTING_MONTHS
    assert fwd_summary.missing_reporting_months == ()
    assert rev_summary.missing_reporting_months == ()

    # Criterion B: forward vs reverse counts, per-month counts, distinct keys, and table contents match
    assert fwd_summary.total_clean_rows_in_db == rev_summary.total_clean_rows_in_db == 24
    assert fwd_summary.total_quarantine_rows_in_db == rev_summary.total_quarantine_rows_in_db == 7
    assert _per_month_counts(fwd_db) == _per_month_counts(rev_db)
    assert len(_per_month_counts(fwd_db)) == 12
    assert _snapshot_business_tables(fwd_db) == _snapshot_business_tables(rev_db)

    for db_path in (fwd_db, rev_db):
        with duckdb.connect(str(db_path), read_only=True) as conn:
            # Criterion A database checks
            clean_months = tuple(
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT ticket_month FROM tickets_clean ORDER BY ticket_month"
                ).fetchall()
            )
            assert clean_months == EXPECTED_REPORTING_MONTHS

            run_log_count, distinct_files, sum_loaded = conn.execute(
                "SELECT COUNT(*), COUNT(DISTINCT source_file), SUM(rows_loaded) FROM run_log"
            ).fetchone()
            assert int(run_log_count) == 12
            assert int(distinct_files) == 12

            orch_success_months = tuple(
                row[0]
                for row in conn.execute(
                    """
                    SELECT reporting_month
                    FROM orchestration_run_log
                    WHERE status = 'SUCCESS'
                    ORDER BY reporting_month
                    """
                ).fetchall()
            )
            assert orch_success_months == EXPECTED_REPORTING_MONTHS

            # Criterion C: explicit duplicate-key SQL check, distinct key equality, and PK constraint
            dup_rows = conn.execute(
                """
                SELECT ticket_id, COUNT(*)
                FROM tickets_clean
                GROUP BY ticket_id
                HAVING COUNT(*) > 1
                """
            ).fetchall()
            assert dup_rows == []

            total_rows, distinct_keys = conn.execute(
                "SELECT COUNT(*), COUNT(DISTINCT ticket_id) FROM tickets_clean"
            ).fetchone()
            assert int(total_rows) == int(distinct_keys) == int(sum_loaded) == 24

            pk_constraints = conn.execute(
                """
                SELECT constraint_type, constraint_column_names
                FROM duckdb_constraints()
                WHERE table_name = 'tickets_clean' AND constraint_type = 'PRIMARY KEY'
                """
            ).fetchall()
            assert pk_constraints == [("PRIMARY KEY", ["ticket_id"])]

        # Verify the PRIMARY KEY constraint actively rejects duplicate inserts at DB level.
        with duckdb.connect(str(db_path)) as conn:
            with pytest.raises(duckdb.ConstraintException):
                conn.execute(
                    """
                    INSERT INTO tickets_clean
                    SELECT * FROM tickets_clean LIMIT 1
                    """
                )


def test_b_repeat_loading_same_month_creates_no_duplicate_business_records(tmp_path: Path) -> None:
    """Criteria A & C: Re-running the same month (skip and reload) creates zero duplicates."""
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

    with duckdb.connect(str(db_path), read_only=True) as conn:
        dup_rows = conn.execute(
            "SELECT ticket_id, COUNT(*) FROM tickets_clean GROUP BY ticket_id HAVING COUNT(*) > 1"
        ).fetchall()
        assert dup_rows == []


def test_c_duplicate_month_inputs_are_handled_safely_and_transparently(tmp_path: Path) -> None:
    """Criterion C: Duplicate monthly inputs in a batch are skipped without loading as separate months."""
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


def test_e_cross_month_ticket_id_collisions_blocked_and_distinguished(tmp_path: Path) -> None:
    """
    Regression test for Section 4: Both exact duplicates and conflicting duplicates across
    different monthly files must block the incoming file before loader.py runs, distinguish
    both collision types, preserve all prior records, and avoid corrupting row reconciliation.
    """
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nov_file = raw_dir / "TB_tickets_2025_11.csv"
    dec_exact_file = raw_dir / "TB_tickets_2025_12.csv"
    jan_conflict_file = raw_dir / "TB_tickets_2026_01.csv"
    feb_mixed_file = raw_dir / "TB_tickets_2026_02.csv"

    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_EXACT", "25-11-2025 10:00", "25-11-2025 12:00", state="CLOSED"),
            _make_ticket_row("SYN_SHARED_CONFLICT", "29-11-2025 10:00", "", state="OPEN"),
        ]
    ).to_csv(nov_file, index=False)

    # Exact duplicate of SYN_SHARED_EXACT (even with PII differences, business row matches identically).
    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_EXACT", "25-11-2025 10:00", "25-11-2025 12:00", state="CLOSED"),
            _make_ticket_row("SYN_DEC_NEW", "05-12-2025 11:00", "", state="OPEN"),
        ]
    ).to_csv(dec_exact_file, index=False)

    # Conflicting record for SYN_SHARED_CONFLICT (state changed from OPEN to CLOSED).
    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_CONFLICT", "01-01-2026 10:00", "01-01-2026 14:00", state="CLOSED"),
            _make_ticket_row("SYN_JAN_NEW", "08-01-2026 09:00", "", state="OPEN"),
        ]
    ).to_csv(jan_conflict_file, index=False)

    # Mixed file containing both an exact duplicate and a conflicting duplicate.
    pd.DataFrame(
        [
            _make_ticket_row("SYN_SHARED_EXACT", "25-11-2025 10:00", "25-11-2025 12:00", state="CLOSED"),
            _make_ticket_row("SYN_SHARED_CONFLICT", "29-11-2025 10:00", "", state="CLOSED"),
            _make_ticket_row("SYN_FEB_NEW", "12-02-2026 09:00", "", state="OPEN"),
        ]
    ).to_csv(feb_mixed_file, index=False)

    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    # Load November cleanly first.
    nov_summary = ingest_twelve_months(
        files=[nov_file],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )
    assert nov_summary.months_succeeded == ("2025-11",)
    assert nov_summary.total_clean_rows_in_db == 2

    # Run December (exact duplicate), January (conflict), and February (mixed).
    collision_summary = ingest_twelve_months(
        files=[
            MonthlyFileSpec(path=dec_exact_file, reporting_month="2025-12"),
            MonthlyFileSpec(path=jan_conflict_file, reporting_month="2026-01"),
            MonthlyFileSpec(path=feb_mixed_file, reporting_month="2026-02"),
        ],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )

    assert collision_summary.months_succeeded == ()
    assert collision_summary.months_failed == ("2025-12", "2026-01", "2026-02")
    assert collision_summary.total_exact_duplicate_keys_blocked == 2
    assert collision_summary.total_conflicting_duplicate_keys_blocked == 2
    assert "2025-12" in collision_summary.missing_reporting_months
    assert "2026-01" in collision_summary.missing_reporting_months
    assert "2026-02" in collision_summary.missing_reporting_months

    by_month = {r.reporting_month: r for r in collision_summary.results}
    assert by_month["2025-12"].exact_duplicate_keys == ("SYN_SHARED_EXACT",)
    assert by_month["2025-12"].conflicting_duplicate_keys == ()
    assert "exact_duplicates=1" in (by_month["2025-12"].error_message or "")

    assert by_month["2026-01"].exact_duplicate_keys == ()
    assert by_month["2026-01"].conflicting_duplicate_keys == ("SYN_SHARED_CONFLICT",)
    assert "conflicting_duplicates=1" in (by_month["2026-01"].error_message or "")

    assert by_month["2026-02"].exact_duplicate_keys == ("SYN_SHARED_EXACT",)
    assert by_month["2026-02"].conflicting_duplicate_keys == ("SYN_SHARED_CONFLICT",)
    assert "exact_duplicates=1" in (by_month["2026-02"].error_message or "")
    assert "conflicting_duplicates=1" in (by_month["2026-02"].error_message or "")

    # Verify November's original rows and run_log are 100% preserved and zero partial rows entered DB.
    with duckdb.connect(str(db_path), read_only=True) as conn:
        run_log_count, sum_loaded = conn.execute(
            "SELECT COUNT(*), SUM(rows_loaded) FROM run_log"
        ).fetchone()
        assert int(run_log_count) == 1
        assert int(sum_loaded) == 2

        clean_rows = conn.execute(
            "SELECT ticket_id, state, source_file FROM tickets_clean ORDER BY ticket_id"
        ).fetchall()
        assert clean_rows == [
            ("SYN_SHARED_CONFLICT", "OPEN", "TB_tickets_2025_11.csv"),
            ("SYN_SHARED_EXACT", "CLOSED", "TB_tickets_2025_11.csv"),
        ]

        dup_rows = conn.execute(
            "SELECT ticket_id, COUNT(*) FROM tickets_clean GROUP BY ticket_id HAVING COUNT(*) > 1"
        ).fetchall()
        assert dup_rows == []


def test_f_run_log_preserves_attempt_history_and_distinguishes_successful_loads(tmp_path: Path) -> None:
    """Criterion A & Test F: Preserve attempt history while tracking 1 successful load per month."""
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

    # Primary loader run_log only holds the 2 committed ingest_month_file runs.
    assert len(run_log_rows) == 2
    run_ids_in_loader_log = {row[0] for row in run_log_rows}

    # Attempt history preserves all 4 records (2 SUCCESS, 1 FAILED, 1 SKIPPED_ALREADY_LOADED).
    assert len(orch_rows) == 4
    successful_months = [r[0] for r in orch_rows if r[2] in ("SUCCESS", "RELOADED")]
    assert sorted(successful_months) == ["2025-11", "2025-12"]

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


def test_cli_all_dir_ignores_targets_csv_and_enforces_twelve_month_completeness(tmp_path: Path) -> None:
    """Verify --all-dir narrows to TB_tickets_20*.csv and exits non-zero if months are missing."""
    raw_dir = tmp_path / "raw"
    files = _create_twelve_month_fixtures(raw_dir)

    # Place an unrelated targets CSV in raw_dir; --all-dir must ignore it.
    pd.DataFrame([{"ISSUE": "NO INTERNET", "HOME_HRS": 24, "BUSINESS_HRS": 4}]).to_csv(
        raw_dir / "TB_tickets_targets.csv", index=False
    )

    # Incomplete batch (only 2 files passed) must return non-zero exit code 1.
    incomplete_exit = orchestrator_main(
        [
            "--files",
            str(files[0]),
            str(files[1]),
            "--db",
            str(tmp_path / "incomplete.duckdb"),
            "--processed-dir",
            str(tmp_path / "inc_processed"),
            "--quarantine-dir",
            str(tmp_path / "inc_quarantine"),
        ]
    )
    assert incomplete_exit == 1

    # Complete 12-month --all-dir run ignores TB_tickets_targets.csv and exits 0.
    full_db = tmp_path / "cli.duckdb"
    exit_code = orchestrator_main(
        [
            "--all-dir",
            str(raw_dir),
            "--db",
            str(full_db),
            "--processed-dir",
            str(tmp_path / "processed"),
            "--quarantine-dir",
            str(tmp_path / "quarantine"),
        ]
    )
    assert exit_code == 0

    with duckdb.connect(str(full_db), read_only=True) as conn:
        run_log_files = {
            row[0] for row in conn.execute("SELECT source_file FROM run_log").fetchall()
        }
        assert len(run_log_files) == 12
        assert "TB_tickets_targets.csv" not in run_log_files


def test_h_allow_reprocess_november_preserves_december_in_multi_month_db(tmp_path: Path) -> None:
    """Reprocessing 2025-11 with allow_reprocess=True when 2025-12 is loaded updates Nov and preserves Dec."""
    raw_dir = tmp_path / "raw"
    files = _create_twelve_month_fixtures(raw_dir)[:2]
    nov_file, dec_file = files[0], files[1]

    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    initial = ingest_twelve_months(
        files=[nov_file, dec_file],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
    )
    assert initial.months_succeeded == ("2025-11", "2025-12")
    assert initial.total_clean_rows_in_db == 4

    with duckdb.connect(str(db_path), read_only=True) as conn:
        dec_snapshot_before = conn.execute(
            """
            SELECT ticket_id, created_at, closed_at, issue_category, area, state, source_file, loaded_at
            FROM tickets_clean
            WHERE ticket_month = '2025-12'
            ORDER BY ticket_id
            """
        ).fetchall()

    # Update November's file (e.g., ticket resolved + one new November ticket) and reprocess only Nov.
    pd.DataFrame(
        [
            _make_ticket_row("SYN_202511_01", "10-11-2025 09:30", "10-11-2025 13:45", area="EDAPPALLY", state="CLOSED"),
            _make_ticket_row("SYN_202511_02", "15-11-2025 11:00", "15-11-2025 14:00", issue="LINK DOWN", area="", state="CLOSED"),
            _make_ticket_row("SYN_202511_03", "20-11-2025 10:00", "", issue="ONT FAULT", area="KALOOR", state="OPEN"),
        ]
    ).to_csv(nov_file, index=False)

    reprocess = ingest_twelve_months(
        files=[nov_file],
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        allow_reprocess=True,
    )

    assert reprocess.months_reloaded == ("2025-11",)
    assert reprocess.months_failed == ()
    assert reprocess.total_exact_duplicate_keys_blocked == 0
    assert reprocess.total_conflicting_duplicate_keys_blocked == 0
    assert reprocess.total_clean_rows_in_db == 5

    with duckdb.connect(str(db_path), read_only=True) as conn:
        dec_snapshot_after = conn.execute(
            """
            SELECT ticket_id, created_at, closed_at, issue_category, area, state, source_file, loaded_at
            FROM tickets_clean
            WHERE ticket_month = '2025-12'
            ORDER BY ticket_id
            """
        ).fetchall()
        assert dec_snapshot_after == dec_snapshot_before

        nov_rows = conn.execute(
            "SELECT ticket_id, state FROM tickets_clean WHERE ticket_month = '2025-11' ORDER BY ticket_id"
        ).fetchall()
        assert nov_rows == [
            ("SYN_202511_01", "CLOSED"),
            ("SYN_202511_02", "CLOSED"),
            ("SYN_202511_03", "OPEN"),
        ]


def test_i_same_batch_cross_month_collision_loads_first_and_blocks_second(tmp_path: Path) -> None:
    """In a single batch against an empty DB, the first month loads and the colliding second is blocked."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nov_file = raw_dir / "TB_tickets_2025_11.csv"
    dec_file = raw_dir / "TB_tickets_2025_12.csv"

    pd.DataFrame(
        [
            _make_ticket_row("SYN_BATCH_COLLIDE", "28-11-2025 10:00", "", state="OPEN"),
            _make_ticket_row("SYN_BATCH_NOV_02", "29-11-2025 11:00", "29-11-2025 13:00", state="CLOSED"),
        ]
    ).to_csv(nov_file, index=False)
    pd.DataFrame(
        [
            _make_ticket_row("SYN_BATCH_COLLIDE", "01-12-2025 09:00", "01-12-2025 12:00", state="CLOSED"),
            _make_ticket_row("SYN_BATCH_DEC_02", "05-12-2025 10:00", "", state="OPEN"),
        ]
    ).to_csv(dec_file, index=False)

    db_path = tmp_path / "empty_start.duckdb"
    summary = ingest_twelve_months(
        # Supply in reverse order to verify canonical ordering loads 2025-11 first and blocks 2025-12.
        files=[dec_file, nov_file],
        db_path=db_path,
        processed_dir=tmp_path / "processed",
        quarantine_dir=tmp_path / "quarantine",
    )

    assert summary.months_succeeded == ("2025-11",)
    assert summary.months_failed == ("2025-12",)
    assert summary.total_conflicting_duplicate_keys_blocked == 1
    assert summary.total_clean_rows_in_db == 2

    by_month = {r.reporting_month: r for r in summary.results}
    assert by_month["2025-11"].status == "SUCCESS"
    assert by_month["2025-12"].status == "FAILED"
    assert by_month["2025-12"].conflicting_duplicate_keys == ("SYN_BATCH_COLLIDE",)

    with duckdb.connect(str(db_path), read_only=True) as conn:
        run_log_files = [row[0] for row in conn.execute("SELECT source_file FROM run_log").fetchall()]
        assert run_log_files == ["TB_tickets_2025_11.csv"]

        clean_rows = conn.execute(
            "SELECT ticket_id, state, source_file FROM tickets_clean ORDER BY ticket_id"
        ).fetchall()
        assert clean_rows == [
            ("SYN_BATCH_COLLIDE", "OPEN", "TB_tickets_2025_11.csv"),
            ("SYN_BATCH_NOV_02", "CLOSED", "TB_tickets_2025_11.csv"),
        ]

        dup_rows = conn.execute(
            "SELECT ticket_id, COUNT(*) FROM tickets_clean GROUP BY ticket_id HAVING COUNT(*) > 1"
        ).fetchall()
        assert dup_rows == []
