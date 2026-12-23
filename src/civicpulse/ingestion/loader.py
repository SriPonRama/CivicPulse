"""Idempotent monthly ingestion into DuckDB + Parquet with run logging."""

from __future__ import annotations

import argparse
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.validation.rules import validate_tickets_dataframe

import utils.transport
import utils.session
DEFAULT_DB_PATH = Path("data/processed/civicpulse.duckdb")
DEFAULT_PROCESSED_DIR = Path("data/processed")
DEFAULT_QUARANTINE_DIR = Path("data/quarantine")

_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS tickets_clean (
    ticket_id VARCHAR PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP,
    issue_category VARCHAR NOT NULL,
    issue_raw VARCHAR NOT NULL,
    area VARCHAR NOT NULL,
    state VARCHAR NOT NULL,
    channel VARCHAR NOT NULL,
    customer_id VARCHAR NOT NULL,
    plan_group VARCHAR NOT NULL,
    plan_raw VARCHAR NOT NULL,
    ticket_month VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    loaded_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets_quarantine (
    quarantine_id VARCHAR PRIMARY KEY,
    source_file VARCHAR NOT NULL,
    row_number INTEGER NOT NULL,
    ticket_id VARCHAR,
    created_raw VARCHAR,
    closed_raw VARCHAR,
    issue_raw VARCHAR,
    area_raw VARCHAR,
    state_raw VARCHAR,
    reason_code VARCHAR NOT NULL,
    quarantined_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS run_log (
    run_id VARCHAR PRIMARY KEY,
    source_file VARCHAR NOT NULL,
    rows_read INTEGER NOT NULL,
    rows_loaded INTEGER NOT NULL,
    rows_set_aside INTEGER NOT NULL,
    duration_sec DOUBLE NOT NULL,
    loaded_at TIMESTAMP NOT NULL
);
"""


@dataclass(frozen=True)
class IngestSummary:
    run_id: str
    source_file: str
    rows_read: int
    rows_loaded: int
    rows_set_aside: int
    total_clean_rows: int
    total_quarantine_rows: int
    duration_sec: float


def ingest_month_file(
    csv_path: Path,
    db_path: Path = DEFAULT_DB_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    quarantine_dir: Path = DEFAULT_QUARANTINE_DIR,
) -> IngestSummary:
    """Load one monthly CSV idempotently into DuckDB and Parquet."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Monthly raw CSV not found: {csv_path}")

    started = time.perf_counter()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    source_file = csv_path.name
    validation = validate_tickets_dataframe(raw_df, source_file=source_file)

    rows_loaded = len(validation.clean_df)
    rows_set_aside = len(validation.quarantine_df)
    if validation.rows_read != rows_loaded + rows_set_aside:
        raise AssertionError("Row accounting invariant violated: rows_read != rows_loaded + rows_set_aside.")

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    loaded_at = pd.Timestamp.utcnow().tz_localize(None).to_pydatetime()

    with duckdb.connect(str(db_path)) as conn:
        conn.execute(_SCHEMA_DDL)
        conn.execute("BEGIN TRANSACTION")
        try:
            conn.execute("DELETE FROM tickets_clean WHERE source_file = ?", [source_file])
            conn.execute("DELETE FROM tickets_quarantine WHERE source_file = ?", [source_file])

            if rows_loaded > 0:
                conn.register("_stage_clean", validation.clean_df)
                conn.execute("DELETE FROM tickets_clean WHERE ticket_id IN (SELECT ticket_id FROM _stage_clean)")
                conn.execute("INSERT INTO tickets_clean SELECT * FROM _stage_clean")
                conn.unregister("_stage_clean")

            if rows_set_aside > 0:
                conn.register("_stage_quarantine", validation.quarantine_df)
                conn.execute("INSERT INTO tickets_quarantine SELECT * FROM _stage_quarantine")
                conn.unregister("_stage_quarantine")

            duration_sec = round(time.perf_counter() - started, 4)
            conn.execute(
                """
                INSERT INTO run_log (run_id, source_file, rows_read, rows_loaded, rows_set_aside, duration_sec, loaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [run_id, source_file, validation.rows_read, rows_loaded, rows_set_aside, duration_sec, loaded_at],
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

        total_clean = int(conn.execute("SELECT COUNT(*) FROM tickets_clean").fetchone()[0])
        total_quarantine = int(conn.execute("SELECT COUNT(*) FROM tickets_quarantine").fetchone()[0])

        clean_pq = processed_dir / "tickets_clean.parquet"
        quarantine_pq = quarantine_dir / "tickets_quarantine.parquet"
        conn.execute(f"COPY tickets_clean TO '{clean_pq.as_posix()}' (FORMAT PARQUET)")
        conn.execute(f"COPY tickets_quarantine TO '{quarantine_pq.as_posix()}' (FORMAT PARQUET)")

    return IngestSummary(
        run_id=run_id,
        source_file=source_file,
        rows_read=validation.rows_read,
        rows_loaded=rows_loaded,
        rows_set_aside=rows_set_aside,
        total_clean_rows=total_clean,
        total_quarantine_rows=total_quarantine,
        duration_sec=duration_sec,
    )


def get_table_row_counts(db_path: Path = DEFAULT_DB_PATH) -> tuple[int, int]:
    """Return (clean_row_count, quarantine_row_count) from DuckDB."""
    with duckdb.connect(str(db_path), read_only=True) as conn:
        clean_count = int(conn.execute("SELECT COUNT(*) FROM tickets_clean").fetchone()[0])
        quarantine_count = int(conn.execute("SELECT COUNT(*) FROM tickets_quarantine").fetchone()[0])
        return clean_count, quarantine_count


def main() -> None:
    parser = argparse.ArgumentParser(description="CivicPulse idempotent monthly ticket ingestion")
    parser.add_argument("--file", type=Path, help="Path to one monthly CSV file")
    parser.add_argument("--all-dir", type=Path, help="Directory of monthly TB_tickets_YYYY_MM.csv files")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()

    files: list[Path] = []
    if args.file:
        files = [args.file]
    elif args.all_dir:
        files = sorted(args.all_dir.glob("TB_tickets_20*.csv"))
    else:
        parser.error("Provide either --file or --all-dir")

    for csv_file in files:
        summary = ingest_month_file(csv_file, db_path=args.db)
        print(
            f"[{summary.source_file}] read={summary.rows_read} loaded={summary.rows_loaded} "
            f"set_aside={summary.rows_set_aside} total_clean={summary.total_clean_rows}"
        )


if __name__ == "__main__":
    main()
