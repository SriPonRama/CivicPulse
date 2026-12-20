"""Integration tests for documented SQL files and DuckDB fact, dimension, and daily table builds."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.transformation.models import MODEL_SQL_ORDER, REPO_ROOT, run_full_pipeline

SQL_DIR = REPO_ROOT / "sql"


def test_sql_folder_has_documented_file_per_table() -> None:
    """Every SQL file in sql/ corresponds to one model table and documents contents and grain at top."""
    sql_files = sorted(p.name for p in SQL_DIR.glob("*.sql"))
    assert sql_files == sorted(MODEL_SQL_ORDER)

    for filename in MODEL_SQL_ORDER:
        header_lines = (SQL_DIR / filename).read_text(encoding="utf-8").splitlines()[:5]
        header = "\n".join(header_lines)
        assert header_lines[0].startswith("-- Table:"), f"{filename} missing '-- Table:' header comment"
        assert "-- Holds:" in header, f"{filename} missing '-- Holds:' comment"
        assert "-- Grain:" in header, f"{filename} missing '-- Grain:' comment"


def test_pipeline_builds_fact_dimension_and_daily_tables_in_duckdb(tmp_path: Path) -> None:
    """Running the full pipeline creates all documented DuckDB tables and Parquet outputs cleanly."""
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"
    raw_dir.mkdir()
    db_path = processed_dir / "civicpulse.duckdb"

    targets_df = pd.DataFrame(
        [
            {"ISSUE": "NO INTERNET", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "LINK DOWN", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "ONT FAULT", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "FREQUENT DISCONNECTION", "HOME_HRS": 48, "BUSINESS_HRS": 8},
            {"ISSUE": "SLOW SPEED", "HOME_HRS": 48, "BUSINESS_HRS": 8},
            {"ISSUE": "WIFI ISSUE", "HOME_HRS": 72, "BUSINESS_HRS": 24},
        ]
    )
    targets_df.to_csv(raw_dir / "TB_tickets_targets.csv", index=False)

    tickets_df = pd.DataFrame(
        [
            {
                "TICKET_ID": "TB1001",
                "CREATED": "01-11-2025 10:00",
                "CLOSED": "01-11-2025 14:00",
                "ISSUE": "NO INTERNET",
                "AREA": "KAKKANAD",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "Secret One",
                "PHONE": "9000000001",
                "CUST_ID": "C001",
                "PLAN": "HOME",
            },
            {
                "TICKET_ID": "TB1002",
                "CREATED": "08-11-2025 09:00",
                "CLOSED": "08-11-2025 15:00",
                "ISSUE": "NO INTERNET",
                "AREA": "",
                "STATE": "CLOSED",
                "VIA": "PHONE",
                "CUST_NAME": "Secret One",
                "PHONE": "9000000001",
                "CUST_ID": "C001",
                "PLAN": "BIZ",
            },
            {
                "TICKET_ID": "TB1003",
                "CREATED": "16-11-2025 09:00",
                "CLOSED": "",
                "ISSUE": "NO INTERNET",
                "AREA": "EDAPPALLY",
                "STATE": "OPEN",
                "VIA": "APP",
                "CUST_NAME": "Secret One",
                "PHONE": "9000000001",
                "CUST_ID": "C001",
                "PLAN": "HOME",
            },
        ]
    )
    tickets_df.to_csv(raw_dir / "TB_tickets_2025_11.csv", index=False)

    counts = run_full_pipeline(
        raw_dir=raw_dir,
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        sql_dir=SQL_DIR,
        targets_csv=raw_dir / "TB_tickets_targets.csv",
    )

    assert counts["dim_targets"] == 6
    assert counts["dim_categories"] == 6
    assert counts["dim_areas"] == 3  # EDAPPALLY, KAKKANAD, Unallocated
    assert counts["dim_calendar"] == 16  # 2025-11-01 through 2025-11-16
    assert counts["fact_tickets"] == 3
    assert counts["daily_ticket_summary"] > 0

    for filename in MODEL_SQL_ORDER:
        table_name = Path(filename).stem
        assert (processed_dir / f"{table_name}.parquet").exists()

    with duckdb.connect(str(db_path), read_only=True) as conn:
        fact_rows = conn.execute(
            """
            SELECT ticket_id, area, sla_target_hours, within_sla, is_repeat_7d, prev_ticket_id
            FROM fact_tickets
            ORDER BY ticket_id
            """
        ).fetchall()
        assert fact_rows == [
            ("TB1001", "KAKKANAD", 24, True, False, None),
            ("TB1002", "Unallocated", 4, False, True, "TB1001"),  # 7 days after TB1001 -> repeat; 6h > 4h BIZ SLA
            ("TB1003", "EDAPPALLY", 24, None, False, None),  # 8 days after TB1002 -> not repeat; OPEN
        ]

        opened_sum, closed_sum = conn.execute(
            "SELECT SUM(tickets_opened), SUM(tickets_closed) FROM daily_ticket_summary"
        ).fetchone()
        assert opened_sum == 3
        assert closed_sum == 2

        for table_name in (Path(f).stem for f in MODEL_SQL_ORDER):
            cols = {row[0] for row in conn.execute(f"DESCRIBE {table_name}").fetchall()}
            assert "CUST_NAME" not in cols and "PHONE" not in cols
