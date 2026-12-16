"""Row-level validation, PII stripping, canonicalization, and Pandera contract checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import pandas as pd
import pandera.pandas as pa

PII_COLUMNS = ("CUST_NAME", "PHONE")

DATE_FORMATS = (
    "%d-%m-%Y %H:%M",
    "%d/%m/%y %I:%M %p",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
)

AREA_ALIASES = {
    "KKD": "KAKKANAD",
    "ALWAYE": "ALUVA",
    "EDAPALLY": "EDAPPALLY",
}

ISSUE_CANONICAL_MAP = {
    "NO INTERNET": "NO INTERNET",
    "NO CONNECTIVITY": "NO INTERNET",
    "INTERNET DOWN": "NO INTERNET",
    "LINK DOWN": "LINK DOWN",
    "LOS / LINK DOWN": "LINK DOWN",
    "SLOW SPEED": "SLOW SPEED",
    "SPEED ISSUE": "SLOW SPEED",
    "LOW SPEED": "SLOW SPEED",
    "ONT FAULT": "ONT FAULT",
    "WIFI ISSUE": "WIFI ISSUE",
    "FREQUENT DISCONNECTION": "FREQUENT DISCONNECTION",
}

EXCLUDED_ISSUE_REASONS = {
    "TEST": "NON_TICKET_TEST_ROW",
    "INSTALLATION": "OUT_OF_SCOPE_INSTALLATION",
    "BILLING": "OUT_OF_SCOPE_BILLING",
}

ALLOWED_STATES = {"OPEN", "CLOSED", "RESOLVED", "AWAITING CUSTOMER"}

CLEAN_TICKETS_SCHEMA = pa.DataFrameSchema(
    columns={
        "ticket_id": pa.Column(str, nullable=False, unique=True),
        "created_at": pa.Column(pa.DateTime, nullable=False),
        "closed_at": pa.Column(pa.DateTime, nullable=True),
        "issue_category": pa.Column(str, pa.Check.isin(list(set(ISSUE_CANONICAL_MAP.values()))), nullable=False),
        "area": pa.Column(str, nullable=False),
        "state": pa.Column(str, pa.Check.isin(list(ALLOWED_STATES)), nullable=False),
        "channel": pa.Column(str, nullable=False),
        "customer_id": pa.Column(str, nullable=False),
        "plan_group": pa.Column(str, pa.Check.isin(["HOME", "BUSINESS", "UNKNOWN"]), nullable=False),
        "ticket_month": pa.Column(str, pa.Check.str_matches(r"^\d{4}-\d{2}$"), nullable=False),
    },
    strict=False,
)


@dataclass(frozen=True)
class ValidationResult:
    """Accountable row partition where rows_read == len(clean_df) + len(quarantine_df)."""

    rows_read: int
    clean_df: pd.DataFrame
    quarantine_df: pd.DataFrame


def parse_timestamp(raw_value: object) -> Optional[datetime]:
    """Parse timestamp string using Tarang Broadband's observed export formats."""
    if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
        return None
    text = str(raw_value).strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def normalize_area(raw_area: object) -> str:
    """Normalize area names; map blanks to 'Unallocated' per BRD rule 11.5."""
    if raw_area is None or (isinstance(raw_area, float) and pd.isna(raw_area)):
        return "Unallocated"
    cleaned = " ".join(str(raw_area).strip().upper().split())
    if not cleaned:
        return "Unallocated"
    return AREA_ALIASES.get(cleaned, cleaned)


def normalize_plan(raw_plan: object) -> str:
    if raw_plan is None or (isinstance(raw_plan, float) and pd.isna(raw_plan)):
        return "UNKNOWN"
    cleaned = str(raw_plan).strip().upper()
    if not cleaned:
        return "UNKNOWN"
    if "BIZ" in cleaned or "BUSINESS" in cleaned:
        return "BUSINESS"
    if "HOME" in cleaned:
        return "HOME"
    return "UNKNOWN"


def _strip_pii(df: pd.DataFrame) -> pd.DataFrame:
    """Drop personal data columns immediately so they never leave raw files."""
    cols_to_drop = [col for col in PII_COLUMNS if col in df.columns]
    return df.drop(columns=cols_to_drop)


def validate_tickets_dataframe(raw_df: pd.DataFrame, source_file: str) -> ValidationResult:
    """Validate structure, sense, and business rules; quarantine failures with reason_code."""
    df = _strip_pii(raw_df.copy())
    rows_read = len(df)
    clean_records: list[dict[str, object]] = []
    quarantine_records: list[dict[str, object]] = []
    seen_ticket_ids: set[str] = set()
    now_ts = pd.Timestamp.utcnow().tz_localize(None).to_pydatetime()

    for idx, row in df.iterrows():
        row_num = int(idx) + 1
        ticket_id = str(row.get("TICKET_ID", "") or "").strip()
        created_raw = str(row.get("CREATED", "") or "").strip()
        closed_raw = str(row.get("CLOSED", "") or "").strip()
        issue_raw = str(row.get("ISSUE", "") or "").strip()
        area_raw = str(row.get("AREA", "") or "").strip()
        state_raw = str(row.get("STATE", "") or "").strip()
        channel_raw = str(row.get("VIA", "") or "").strip() or "UNKNOWN"
        customer_id = str(row.get("CUST_ID", "") or "").strip()
        plan_raw = str(row.get("PLAN", "") or "").strip()

        reason_code = _check_row_reason(
            ticket_id=ticket_id,
            created_raw=created_raw,
            closed_raw=closed_raw,
            issue_raw=issue_raw,
            state_raw=state_raw,
            customer_id=customer_id,
            seen_ticket_ids=seen_ticket_ids,
        )
        if reason_code is not None:
            quarantine_records.append(
                {
                    "quarantine_id": f"{source_file}:{row_num}",
                    "source_file": source_file,
                    "row_number": row_num,
                    "ticket_id": ticket_id or None,
                    "created_raw": created_raw or None,
                    "closed_raw": closed_raw or None,
                    "issue_raw": issue_raw or None,
                    "area_raw": area_raw or None,
                    "state_raw": state_raw or None,
                    "reason_code": reason_code,
                    "quarantined_at": now_ts,
                }
            )
            continue

        seen_ticket_ids.add(ticket_id)
        created_at = parse_timestamp(created_raw)
        closed_at = parse_timestamp(closed_raw)
        assert created_at is not None

        clean_records.append(
            {
                "ticket_id": ticket_id,
                "created_at": created_at,
                "closed_at": closed_at,
                "issue_category": ISSUE_CANONICAL_MAP[issue_raw.upper()],
                "issue_raw": issue_raw,
                "area": normalize_area(area_raw),
                "state": state_raw.upper(),
                "channel": channel_raw.upper(),
                "customer_id": customer_id,
                "plan_group": normalize_plan(plan_raw),
                "plan_raw": plan_raw or "UNKNOWN",
                "ticket_month": created_at.strftime("%Y-%m"),
                "source_file": source_file,
                "loaded_at": now_ts,
            }
        )

    clean_df = pd.DataFrame(
        clean_records,
        columns=[
            "ticket_id",
            "created_at",
            "closed_at",
            "issue_category",
            "issue_raw",
            "area",
            "state",
            "channel",
            "customer_id",
            "plan_group",
            "plan_raw",
            "ticket_month",
            "source_file",
            "loaded_at",
        ],
    )
    if not clean_df.empty:
        clean_df["created_at"] = pd.to_datetime(clean_df["created_at"])
        clean_df["closed_at"] = pd.to_datetime(clean_df["closed_at"])
        clean_df = CLEAN_TICKETS_SCHEMA.validate(clean_df)

    quarantine_df = pd.DataFrame(
        quarantine_records,
        columns=[
            "quarantine_id",
            "source_file",
            "row_number",
            "ticket_id",
            "created_raw",
            "closed_raw",
            "issue_raw",
            "area_raw",
            "state_raw",
            "reason_code",
            "quarantined_at",
        ],
    )
    return ValidationResult(rows_read=rows_read, clean_df=clean_df, quarantine_df=quarantine_df)


def _check_row_reason(
    ticket_id: str,
    created_raw: str,
    closed_raw: str,
    issue_raw: str,
    state_raw: str,
    customer_id: str,
    seen_ticket_ids: set[str],
) -> Optional[str]:
    if not ticket_id:
        return "MISSING_TICKET_ID"
    if ticket_id in seen_ticket_ids:
        return "DUPLICATE_IN_FILE"
    issue_upper = issue_raw.upper()
    if issue_upper in EXCLUDED_ISSUE_REASONS:
        return EXCLUDED_ISSUE_REASONS[issue_upper]
    if issue_upper not in ISSUE_CANONICAL_MAP:
        return "UNKNOWN_ISSUE_CATEGORY"
    created_at = parse_timestamp(created_raw)
    if created_at is None:
        return "INVALID_CREATED_TIMESTAMP"
    if closed_raw:
        closed_at = parse_timestamp(closed_raw)
        if closed_at is None:
            return "INVALID_CLOSED_TIMESTAMP"
        if closed_at < created_at:
            return "CLOSED_BEFORE_CREATED"
    if state_raw.upper() not in ALLOWED_STATES:
        return "INVALID_STATE"
    if not customer_id:
        return "MISSING_CUSTOMER_ID"
    return None
