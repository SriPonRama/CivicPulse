"""Build DuckDB dimension, fact, and daily summary tables from documented SQL files."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from civicpulse.ingestion.loader import (
    DEFAULT_DB_PATH,
    DEFAULT_PROCESSED_DIR,
    DEFAULT_QUARANTINE_DIR,
    ingest_month_file,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_SQL_DIR = REPO_ROOT / "sql"
DEFAULT_TARGETS_CSV = REPO_ROOT / "data" / "raw" / "TB_tickets_targets.csv"

MODEL_SQL_ORDER = (
    "dim_targets.sql",
    "dim_categories.sql",
    "dim_areas.sql",
    "dim_calendar.sql",
    "fact_tickets.sql",
    "daily_ticket_summary.sql",
)


def _resolve_sql_text(sql_path: Path, targets_csv: Path) -> str:
    """Read SQL file and bind the targets CSV path cleanly for any working directory."""
    sql_text = sql_path.read_text(encoding="utf-8")
    if sql_path.name == "dim_targets.sql":
        sql_text = sql_text.replace("data/raw/TB_tickets_targets.csv", targets_csv.resolve().as_posix())
    return sql_text


def build_analytical_tables(
    db_path: Path = DEFAULT_DB_PATH,
    sql_dir: Path = DEFAULT_SQL_DIR,
    targets_csv: Path = DEFAULT_TARGETS_CSV,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> dict[str, int]:
    """Execute documented SQL files in dependency order to build DuckDB tables and Parquet outputs."""
    if not targets_csv.exists():
        raise FileNotFoundError(f"SLA targets CSV not found: {targets_csv}")

    processed_dir.mkdir(parents=True, exist_ok=True)
    row_counts: dict[str, int] = {}

    with duckdb.connect(str(db_path)) as conn:
        for filename in MODEL_SQL_ORDER:
            sql_path = sql_dir / filename
            if not sql_path.exists():
                raise FileNotFoundError(f"Expected SQL model file not found: {sql_path}")

            table_name = sql_path.stem
            sql_text = _resolve_sql_text(sql_path, targets_csv)
            conn.execute(sql_text)

            row_counts[table_name] = int(conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0])
            parquet_path = processed_dir / f"{table_name}.parquet"
            conn.execute(f"COPY {table_name} TO '{parquet_path.as_posix()}' (FORMAT PARQUET)")

    return row_counts


def run_full_pipeline(
    raw_dir: Path = DEFAULT_RAW_DIR,
    db_path: Path = DEFAULT_DB_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    quarantine_dir: Path = DEFAULT_QUARANTINE_DIR,
    sql_dir: Path = DEFAULT_SQL_DIR,
    targets_csv: Path | None = None,
) -> dict[str, int]:
    """Ingest all monthly CSVs idempotently and build all DuckDB analytical tables."""
    monthly_files = sorted(raw_dir.glob("TB_tickets_20*.csv"))
    if not monthly_files:
        raise FileNotFoundError(f"No monthly ticket CSVs found in {raw_dir}")

    resolved_targets = targets_csv or (raw_dir / "TB_tickets_targets.csv")
    for csv_file in monthly_files:
        ingest_month_file(
            csv_file,
            db_path=db_path,
            processed_dir=processed_dir,
            quarantine_dir=quarantine_dir,
        )

    return build_analytical_tables(
        db_path=db_path,
        sql_dir=sql_dir,
        targets_csv=resolved_targets,
        processed_dir=processed_dir,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CivicPulse ingestion and SQL model pipeline")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--quarantine-dir", type=Path, default=DEFAULT_QUARANTINE_DIR)
    parser.add_argument("--sql-dir", type=Path, default=DEFAULT_SQL_DIR)
    parser.add_argument("--targets-csv", type=Path, default=None)
    parser.add_argument(
        "--models-only",
        action="store_true",
        help="Skip CSV ingestion and rebuild analytical SQL tables from existing tickets_clean.",
    )
    args = parser.parse_args()

    if args.models_only:
        targets = args.targets_csv or (args.raw_dir / "TB_tickets_targets.csv")
        counts = build_analytical_tables(
            db_path=args.db,
            sql_dir=args.sql_dir,
            targets_csv=targets,
            processed_dir=args.processed_dir,
        )
    else:
        counts = run_full_pipeline(
            raw_dir=args.raw_dir,
            db_path=args.db,
            processed_dir=args.processed_dir,
            quarantine_dir=args.quarantine_dir,
            sql_dir=args.sql_dir,
            targets_csv=args.targets_csv,
        )

    for table_name, count in counts.items():
        print(f"[{table_name}] rows={count}")


if __name__ == "__main__":
    main()
