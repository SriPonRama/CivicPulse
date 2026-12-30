"""Integration tests for Week 3 review-figure SQL parity and Week 2 quarantine preservation."""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

from civicpulse.transformation.models import REPO_ROOT, run_full_pipeline

SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from verify_review_figures import verify_review_figures


def test_reproducing_sql_queries_match_central_measures_and_preserve_rejects(tmp_path: Path) -> None:
    """Reproducing SQL queries match compute_service_measures() and failing rows remain in rejects."""
    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"
    db_path = processed_dir / "civicpulse.duckdb"
    raw_dir.mkdir(parents=True)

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

    pd.DataFrame(
        [
            {
                "TICKET_ID": "TB1",
                "CREATED": "01-11-2025 10:00",
                "CLOSED": "01-11-2025 12:00",
                "ISSUE": "NO INTERNET",
                "AREA": "KAKKANAD",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "A",
                "PHONE": "9000000001",
                "CUST_ID": "C1",
                "PLAN": "HOME",
            },
            {
                "TICKET_ID": "TB2",
                "CREATED": "02-11-2025 10:00",
                "CLOSED": "02-11-2025 16:00",
                "ISSUE": "LINK DOWN",
                "AREA": "KALOOR",
                "STATE": "CLOSED",
                "VIA": "PHONE",
                "CUST_NAME": "B",
                "PHONE": "9000000002",
                "CUST_ID": "C2",
                "PLAN": "BIZ",
            },
            {
                "TICKET_ID": "TB3",
                "CREATED": "03-11-2025 10:00",
                "CLOSED": "03-11-2025 18:00",
                "ISSUE": "SLOW SPEED",
                "AREA": "ALUVA",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "C",
                "PHONE": "9000000003",
                "CUST_ID": "C3",
                "PLAN": "OTHER",
            },
            {
                "TICKET_ID": "TB4",
                "CREATED": "04-11-2025 10:00",
                "CLOSED": "",
                "ISSUE": "WIFI ISSUE",
                "AREA": "",
                "STATE": "AWAITING CUSTOMER",
                "VIA": "APP",
                "CUST_NAME": "D",
                "PHONE": "9000000004",
                "CUST_ID": "C4",
                "PLAN": "HOME",
            },
            # Failing/out-of-scope rows that must be set aside in tickets_quarantine without correction
            {
                "TICKET_ID": "TB5",
                "CREATED": "05-11-2025 10:00",
                "CLOSED": "05-11-2025 08:00",
                "ISSUE": "NO INTERNET",
                "AREA": "KAKKANAD",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "E",
                "PHONE": "9000000005",
                "CUST_ID": "C5",
                "PLAN": "HOME",
            },
            {
                "TICKET_ID": "TB6",
                "CREATED": "06-11-2025 10:00",
                "CLOSED": "06-11-2025 11:00",
                "ISSUE": "BILLING",
                "AREA": "KAKKANAD",
                "STATE": "CLOSED",
                "VIA": "APP",
                "CUST_NAME": "F",
                "PHONE": "9000000006",
                "CUST_ID": "C6",
                "PLAN": "HOME",
            },
        ]
    ).to_csv(raw_dir / "TB_tickets_2025_11.csv", index=False)

    run_full_pipeline(
        raw_dir=raw_dir,
        db_path=db_path,
        processed_dir=processed_dir,
        quarantine_dir=quarantine_dir,
        targets_csv=raw_dir / "TB_tickets_targets.csv",
    )

    measures = verify_review_figures(db_path)
    assert measures.ticket_volume == 4
    assert measures.closed_ticket_count == 3
    assert measures.open_backlog == 1
    assert measures.sla_met_count == 1  # TB1 (2h <= 24h); TB2 (6h > 4h BIZ); TB3 excluded (UNKNOWN plan)
    assert measures.sla_eligible_closed_count == 2
    assert measures.unknown_plan_closed_count == 1

    with duckdb.connect(str(db_path), read_only=True) as conn:
        rejects = conn.execute(
            "SELECT ticket_id, created_raw, closed_raw, reason_code FROM tickets_quarantine ORDER BY ticket_id"
        ).fetchall()
    assert rejects == [
        ("TB5", "05-11-2025 10:00", "05-11-2025 08:00", "CLOSED_BEFORE_CREATED"),
        ("TB6", "06-11-2025 10:00", "06-11-2025 11:00", "OUT_OF_SCOPE_BILLING"),
    ]
