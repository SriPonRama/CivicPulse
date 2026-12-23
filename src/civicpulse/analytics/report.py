"""Minimal report consumer generating summaries exclusively from centralized measures."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

from civicpulse.analytics.measures import (
    DataSource,
    ServiceMeasures,
    compute_service_measures,
)
from civicpulse.ingestion.loader import DEFAULT_DB_PATH

DEFAULT_REPORT_PATH = Path("reports/service_measures_report.md")


def generate_service_report_data(
    source: DataSource = DEFAULT_DB_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
) -> ServiceMeasures:
    """Fetch all five report KPIs strictly from the centralized measures module."""
    return compute_service_measures(
        source,
        start_date=start_date,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
    )


def format_service_report_markdown(measures: ServiceMeasures) -> str:
    """Render a concise Markdown service-measures report from centralized results."""
    median_str = (
        f"{measures.median_time_to_close_hours:.2f} hours"
        if measures.median_time_to_close_hours is not None
        else "N/A"
    )
    p90_str = (
        f"{measures.p90_time_to_close_hours:.2f} hours"
        if measures.p90_time_to_close_hours is not None
        else "N/A"
    )
    sla_str = (
        f"{measures.share_closed_within_sla:.2f}%"
        if measures.share_closed_within_sla is not None
        else "N/A"
    )

    lines = [
        "# CivicPulse – Centralized Service Measures Report",
        "",
        "| Measure | Value | Notes |",
        "| :--- | :--- | :--- |",
        f"| **Ticket Volume** | {measures.ticket_volume} | Deduplicated qualifying tickets in reporting scope |",
        f"| **Median Time to Close** | {median_str} | {measures.time_to_close_basis} ({measures.closed_ticket_count} closed) |",
        f"| **90th Percentile Time to Close** | {p90_str} | {measures.percentile_method} |",
        f"| **Open Backlog** | {measures.open_backlog} | Confirmed open states (`OPEN`, `AWAITING CUSTOMER`) plus post-cutoff closures ({measures.missing_state_unclosed_count} missing-state unclosed excluded) |",
        (
            f"| **Share Closed Within Allowed Time** | {sla_str} | "
            f"{measures.sla_met_count}/{measures.sla_eligible_closed_count} known-plan closed tickets "
            f"(Home: 24h, Business: 4h; {measures.unknown_plan_closed_count} UNKNOWN-plan closed excluded) |"
        ),
        "",
        "## Business-Rule Limitations & Open Dependencies",
        "",
        f"- **Duration Basis:** Figures reflect `{measures.time_to_close_basis}`, not confirmed `CREATED` to `RESOLVED` duration (~60% auto-close ~48h after resolution; closing rule pending Ms. Pillai).",
        f"- **Waiting Time:** Customer waiting time is unavailable in supplied exports; `AWAITING CUSTOMER` tickets in scope = {measures.awaiting_customer_count} (waiting time: Unknown).",
        f"- **Provisional Exclusions & Outages:** `TEST` rows are always excluded; provisional `INSTALLATION`/`BILLING` exclusions applied = `{measures.provisional_exclusions_applied}` (pending Anoop Menon confirmation); dual outage views await the NOC outage log and matching rule.",
        f"- **Missing-State Unclosed Records:** {measures.missing_state_unclosed_count} record(s) with missing/unknown `state` and missing `closed_at` were surfaced separately rather than automatically classified as open.",
    ]
    return "\n".join(lines) + "\n"


def write_service_report(
    source: DataSource = DEFAULT_DB_PATH,
    output_path: Path = DEFAULT_REPORT_PATH,
    *,
    start_date: date | datetime | str | None = None,
    end_date: date | datetime | str | None = None,
    as_of: date | datetime | str | None = None,
    areas: Sequence[str] | None = None,
    issue_categories: Sequence[str] | None = None,
) -> tuple[ServiceMeasures, Path]:
    """Compute centralized service measures and write the Markdown summary report."""
    measures = generate_service_report_data(
        source,
        start_date=start_date,
        end_date=end_date,
        as_of=as_of,
        areas=areas,
        issue_categories=issue_categories,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(format_service_report_markdown(measures), encoding="utf-8")
    return measures, output_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate CivicPulse centralized service measures report")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--start-date", type=str, default=None)
    parser.add_argument("--end-date", type=str, default=None)
    args = parser.parse_args(argv)

    measures, out_path = write_service_report(
        source=args.db,
        output_path=args.output,
        start_date=args.start_date,
        end_date=args.end_date,
    )
    print(format_service_report_markdown(measures))
    print(f"Report written to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
