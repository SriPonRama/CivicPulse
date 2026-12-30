"""Verify that standalone SQL queries reproduce centralized Week 3 review figures identically."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import duckdb

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from civicpulse.analytics.measures import (
    BUSINESS_SLA_HOURS,
    HOME_SLA_HOURS,
    ServiceMeasures,
    compute_service_measures,
)
from civicpulse.ingestion.loader import DEFAULT_DB_PATH

REVIEW_SQL_VOLUME_AND_BACKLOG = """
SELECT
    COUNT(*)::BIGINT AS ticket_volume,
    COUNT(*) FILTER (
        WHERE closed_at IS NULL
          AND state IN ('OPEN', 'AWAITING CUSTOMER')
    )::BIGINT AS open_backlog,
    COUNT(*) FILTER (
        WHERE state = 'AWAITING CUSTOMER'
    )::BIGINT AS awaiting_customer_count
FROM fact_tickets;
"""

REVIEW_SQL_TIME_TO_CLOSE = """
SELECT
    COUNT(*)::BIGINT AS closed_ticket_count,
    MEDIAN(EPOCH(closed_at - created_at) / 3600.0)::DOUBLE AS median_time_to_close_hours,
    QUANTILE_CONT(EPOCH(closed_at - created_at) / 3600.0, 0.90)::DOUBLE AS p90_time_to_close_hours
FROM fact_tickets
WHERE closed_at IS NOT NULL
  AND closed_at >= created_at
  AND state NOT IN ('OPEN', 'AWAITING CUSTOMER');
"""

REVIEW_SQL_SLA_SHARE = f"""
WITH sla_eval AS (
    SELECT
        EPOCH(closed_at - created_at) / 3600.0 AS elapsed_hours,
        CASE
            WHEN plan_group = 'HOME' THEN {HOME_SLA_HOURS}
            WHEN plan_group = 'BUSINESS' THEN {BUSINESS_SLA_HOURS}
            ELSE NULL
        END AS sla_target_hours
    FROM fact_tickets
    WHERE closed_at IS NOT NULL
      AND closed_at >= created_at
      AND state NOT IN ('OPEN', 'AWAITING CUSTOMER')
)
SELECT
    COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL AND elapsed_hours <= sla_target_hours)::BIGINT AS sla_met_count,
    COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL)::BIGINT AS sla_eligible_closed_count,
    COUNT(*) FILTER (WHERE sla_target_hours IS NULL)::BIGINT AS unknown_plan_closed_count,
    CASE
        WHEN COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL) > 0
        THEN (
            COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL AND elapsed_hours <= sla_target_hours) * 100.0
            / COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL)
        )
        ELSE NULL
    END AS share_closed_within_sla
FROM sla_eval;
"""


def _assert_close(actual: float | None, expected: float | None, label: str) -> None:
    if actual is None or expected is None:
        assert actual is None and expected is None, f"{label}: {actual} != {expected}"
        return
    assert math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9), f"{label}: {actual} != {expected}"


def verify_review_figures(db_path: Path = DEFAULT_DB_PATH) -> ServiceMeasures:
    """Execute the three reproducing SQL queries and assert parity with compute_service_measures()."""
    if not db_path.exists():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")

    measures = compute_service_measures(db_path)

    with duckdb.connect(str(db_path), read_only=True) as conn:
        vol_row = conn.execute(REVIEW_SQL_VOLUME_AND_BACKLOG).fetchone()
        ttc_row = conn.execute(REVIEW_SQL_TIME_TO_CLOSE).fetchone()
        sla_row = conn.execute(REVIEW_SQL_SLA_SHARE).fetchone()

    assert vol_row is not None and ttc_row is not None and sla_row is not None

    assert int(vol_row[0]) == measures.ticket_volume
    assert int(vol_row[1]) == measures.open_backlog
    assert int(vol_row[2]) == measures.awaiting_customer_count

    assert int(ttc_row[0]) == measures.closed_ticket_count
    _assert_close(ttc_row[1], measures.median_time_to_close_hours, "median_time_to_close_hours")
    _assert_close(ttc_row[2], measures.p90_time_to_close_hours, "p90_time_to_close_hours")

    assert int(sla_row[0]) == measures.sla_met_count
    assert int(sla_row[1]) == measures.sla_eligible_closed_count
    assert int(sla_row[2]) == measures.unknown_plan_closed_count
    _assert_close(sla_row[3], measures.share_closed_within_sla, "share_closed_within_sla")

    return measures


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Week 3 review figures via reproducing DuckDB SQL")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()

    measures = verify_review_figures(args.db)
    print(f"1. Ticket Volume: {measures.ticket_volume:,} | Open Backlog: {measures.open_backlog:,}")
    print(
        f"2. Time to Close (provisional): median={measures.median_time_to_close_hours:.2f} hrs, "
        f"p90={measures.p90_time_to_close_hours:.2f} hrs ({measures.closed_ticket_count:,} closed)"
    )
    print(
        f"3. Share Closed Within SLA: {measures.share_closed_within_sla:.2f}% "
        f"({measures.sla_met_count:,}/{measures.sla_eligible_closed_count:,})"
    )
    print("SQL parity check PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
