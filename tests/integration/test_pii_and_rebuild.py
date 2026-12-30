"""Week 4 verification tests: zero PII outside raw files and clean single-command pipeline rebuild."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.analytics.report import format_service_report_markdown, generate_service_report_data
from civicpulse.dashboard.app import format_dashboard_kpi_summary, load_dashboard_measures
from civicpulse.transformation.models import MODEL_SQL_ORDER, REPO_ROOT

FORBIDDEN_PII_COLUMN_NAMES = frozenset(
    {"CUST_NAME", "PHONE", "CUSTOMER_NAME", "MOBILE", "EMAIL", "ADDRESS", "CONTACT"}
)
PHONE_PATTERN = re.compile(r"\b\d{10}\b")
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

EXPECTED_TABLES = {
    "run_log",
    "tickets_clean",
    "tickets_quarantine",
    *(Path(f).stem for f in MODEL_SQL_ORDER),
}


def _assert_no_pii_in_dataframe(
    df: pd.DataFrame,
    source_label: str,
    forbidden_names: set[str],
    forbidden_phones: set[str],
) -> None:
    """Assert neither PII columns nor raw personal values appear in an analytical table/file."""
    for col in df.columns:
        upper = col.upper()
        if col != "area_name":
            assert upper not in FORBIDDEN_PII_COLUMN_NAMES, f"PII column {col!r} in {source_label}"
            assert not any(tok in upper for tok in ("CUST_NAME", "PHONE", "MOBILE", "EMAIL", "ADDRESS")), (
                f"Suspicious personal column {col!r} in {source_label}"
            )

    for col in df.select_dtypes(include=["object", "string"]).columns:
        values = df[col].dropna().astype(str)
        assert not values.str.contains(PHONE_PATTERN).any(), f"10-digit phone leaked in {source_label}.{col}"
        assert not values.str.contains(EMAIL_PATTERN).any(), f"Email leaked in {source_label}.{col}"
        assert not (set(values) & forbidden_phones), f"Raw phone value leaked in {source_label}.{col}"
        assert not (set(values) & forbidden_names), f"Raw customer name leaked in {source_label}.{col}"


def test_clean_slate_one_command_rebuild_and_zero_pii(tmp_path: Path) -> None:
    """Deleting DuckDB and running scripts/run_pipeline.py rebuilds all tables with zero PII leaks."""
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"
    db_path = processed_dir / "civicpulse.duckdb"
    raw_dir.mkdir(parents=True)
    processed_dir.mkdir(parents=True)
    quarantine_dir.mkdir(parents=True)

    # Pre-seed stale DB/Parquet files and delete them to mimic clean-slate rebuild
    db_path.write_text("stale", encoding="utf-8")
    stale_pq = processed_dir / "fact_tickets.parquet"
    stale_pq.write_text("stale", encoding="utf-8")
    db_path.unlink()
    stale_pq.unlink()

    pd.DataFrame(
        [
            {"ISSUE": "NO INTERNET", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "LINK DOWN", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "ONT FAULT", "HOME_HRS": 24, "BUSINESS_HRS": 4},
            {"ISSUE": "FREQUENT DISCONNECTION", "HOME_HRS": 48, "BUSINESS_HRS": 8},
            {"ISSUE": "SLOW SPEED", "HOME_HRS": 48, "BUSINESS_HRS": 8},
            {"ISSUE": "WIFI ISSUE", "HOME_HRS": 72, "BUSINESS_HRS": 24},
        ]
    ).to_csv(raw_dir / "TB_tickets_targets.csv", index=False)

    raw_rows = [
        {
            "TICKET_ID": "TB910001",
            "CREATED": "01-11-2025 10:00",
            "CLOSED": "01-11-2025 14:00",
            "ISSUE": "NO INTERNET",
            "AREA": "KAKKANAD",
            "STATE": "CLOSED",
            "VIA": "APP",
            "CUST_NAME": "Asha Nair",
            "PHONE": "9876543210",
            "CUST_ID": "C91001",
            "PLAN": "HOME",
        },
        {
            "TICKET_ID": "TB910002",
            "CREATED": "03-11-2025 09:00",
            "CLOSED": "",
            "ISSUE": "LINK DOWN",
            "AREA": "",
            "STATE": "OPEN",
            "VIA": "PHONE",
            "CUST_NAME": "Rohan Menon",
            "PHONE": "9123456789",
            "CUST_ID": "C91002",
            "PLAN": "BIZ",
        },
        {
            "TICKET_ID": "TB910003",
            "CREATED": "04-11-2025 11:00",
            "CLOSED": "04-11-2025 12:00",
            "ISSUE": "INSTALLATION",
            "AREA": "KALOOR",
            "STATE": "CLOSED",
            "VIA": "WHATSAPP",
            "CUST_NAME": "Meera Pillai",
            "PHONE": "9988776655",
            "CUST_ID": "C91003",
            "PLAN": "HOME",
        },
    ]
    pd.DataFrame(raw_rows).to_csv(raw_dir / "TB_tickets_2025_11.csv", index=False)

    forbidden_names = {row["CUST_NAME"] for row in raw_rows}
    forbidden_phones = {row["PHONE"] for row in raw_rows}

    cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "run_pipeline.py"),
        "--raw-dir",
        str(raw_dir),
        "--db",
        str(db_path),
        "--processed-dir",
        str(processed_dir),
        "--quarantine-dir",
        str(quarantine_dir),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, f"Pipeline rebuild failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    assert db_path.exists()

    with duckdb.connect(str(db_path), read_only=True) as conn:
        tables = {row[0] for row in conn.execute("SHOW TABLES").fetchall()}
        assert EXPECTED_TABLES.issubset(tables)

        for table_name in sorted(EXPECTED_TABLES):
            df = conn.execute(f"SELECT * FROM {table_name}").fetchdf()
            _assert_no_pii_in_dataframe(df, f"duckdb:{table_name}", forbidden_names, forbidden_phones)

        for pq in sorted(list(processed_dir.glob("*.parquet")) + list(quarantine_dir.glob("*.parquet"))):
            df = conn.execute(f"SELECT * FROM read_parquet('{pq.as_posix()}')").fetchdf()
            _assert_no_pii_in_dataframe(df, f"parquet:{pq.name}", forbidden_names, forbidden_phones)

    # Confirm dashboard and report consumers stay free of personal data
    dash_summary = format_dashboard_kpi_summary(load_dashboard_measures(db_path))
    report_md = format_service_report_markdown(generate_service_report_data(db_path))
    combined_outputs = f"{dash_summary}\n{report_md}"
    for pii_value in forbidden_names | forbidden_phones:
        assert pii_value not in combined_outputs
    assert not PHONE_PATTERN.search(combined_outputs)
    assert not EMAIL_PATTERN.search(combined_outputs)
