"""Week 2 Repeat-Load Test: confirms loading the same month twice leaves row counts unchanged."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.ingestion.loader import get_table_row_counts, ingest_month_file

SAMPLE_MONTH_CSV = Path(__file__).resolve().parents[1] / "data" / "raw" / "TB_tickets_2025_11.csv"


def _resolve_month_csv(tmp_path: Path) -> Path:
    """Use real November 2025 Tarang Broadband file when present, or deterministic CI sample."""
    if SAMPLE_MONTH_CSV.exists():
        return SAMPLE_MONTH_CSV

    sample_path = tmp_path / "TB_tickets_2025_11.csv"
    sample_df = pd.DataFrame(
        [
            {
                "TICKET_ID": "TB100110",
                "CREATED": "30-11-2025 12:22",
                "CLOSED": "",
                "ISSUE": "NO INTERNET",
                "AREA": "EDAPPALLY",
                "STATE": "OPEN",
                "VIA": "PHONE",
                "CUST_NAME": "Redacted Person",
                "PHONE": "9000000001",
                "CUST_ID": "C12094",
                "PLAN": "HOME",
            },
            {
                "TICKET_ID": "TB100111",
                "CREATED": "21-11-2025 10:10",
                "CLOSED": "21-11-2025 14:37",
                "ISSUE": "LINK DOWN",
                "AREA": "",
                "STATE": "closed",
                "VIA": "APP",
                "CUST_NAME": "Redacted Person 2",
                "PHONE": "9000000002",
                "CUST_ID": "C17976",
                "PLAN": "BIZ",
            },
            {
                "TICKET_ID": "TB100112",
                "CREATED": "22-11-2025 09:00",
                "CLOSED": "22-11-2025 09:10",
                "ISSUE": "INSTALLATION",
                "AREA": "KALOOR",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "Redacted Person 3",
                "PHONE": "9000000003",
                "CUST_ID": "C17977",
                "PLAN": "HOME",
            },
        ]
    )
    sample_df.to_csv(sample_path, index=False)
    return sample_path


def test_loading_same_month_twice_leaves_row_counts_unchanged(tmp_path: Path) -> None:
    """Load one month, record row count, load it again, print both counts, and assert equality."""
    month_csv = _resolve_month_csv(tmp_path)
    db_path = tmp_path / "civicpulse.duckdb"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    first_summary = ingest_month_file(
        month_csv, db_path=db_path, processed_dir=processed_dir, quarantine_dir=quarantine_dir
    )
    first_clean_count, first_quarantine_count = get_table_row_counts(db_path=db_path)

    second_summary = ingest_month_file(
        month_csv, db_path=db_path, processed_dir=processed_dir, quarantine_dir=quarantine_dir
    )
    second_clean_count, second_quarantine_count = get_table_row_counts(db_path=db_path)

    print(
        f"\n[Repeat-Load Check: {month_csv.name}] "
        f"First load clean rows = {first_clean_count}, Second load clean rows = {second_clean_count} | "
        f"First quarantine rows = {first_quarantine_count}, Second quarantine rows = {second_quarantine_count}"
    )

    assert first_clean_count == second_clean_count
    assert first_quarantine_count == second_quarantine_count
    assert first_clean_count > 0
    assert first_summary.rows_read == first_summary.rows_loaded + first_summary.rows_set_aside
    assert second_summary.rows_read == second_summary.rows_loaded + second_summary.rows_set_aside

    with duckdb.connect(str(db_path), read_only=True) as conn:
        run_log_count = int(conn.execute("SELECT COUNT(*) FROM run_log").fetchone()[0])
        clean_cols = {row[0] for row in conn.execute("DESCRIBE tickets_clean").fetchall()}
        quarantine_cols = {row[0] for row in conn.execute("DESCRIBE tickets_quarantine").fetchall()}

    assert run_log_count == 2
    assert "CUST_NAME" not in clean_cols and "PHONE" not in clean_cols
    assert "CUST_NAME" not in quarantine_cols and "PHONE" not in quarantine_cols
