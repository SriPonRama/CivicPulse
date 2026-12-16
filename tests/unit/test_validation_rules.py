"""Unit tests covering every Week 1/Week 2 row-check reason code, normalization rule, and PII guardrail."""

from __future__ import annotations

import pandas as pd

from civicpulse.validation.rules import validate_tickets_dataframe


def _base_row(**overrides: str) -> dict[str, str]:
    row = {
        "TICKET_ID": "TB900001",
        "CREATED": "21-11-2025 10:10",
        "CLOSED": "21-11-2025 14:37",
        "ISSUE": "NO INTERNET",
        "AREA": "KAKKANAD",
        "STATE": "CLOSED",
        "VIA": "APP",
        "CUST_NAME": "Secret Name",
        "PHONE": "9999999999",
        "CUST_ID": "C90001",
        "PLAN": "HOME",
    }
    row.update(overrides)
    return row


def test_all_reason_codes_are_quarantined_with_row_accounting() -> None:
    rows = [
        _base_row(TICKET_ID="TB1", CREATED="21-11-2025 10:10", CLOSED="21-11-2025 12:00", AREA=""),
        _base_row(
            TICKET_ID="TB2",
            CREATED="05/03/26 03:36 PM",
            CLOSED="05/03/26 05:42 PM",
            AREA="kkd",
            ISSUE="No connectivity",
            PLAN="Home 100",
        ),
        _base_row(
            TICKET_ID="TB3",
            CREATED="2026-07-19T21:50:00",
            CLOSED="",
            STATE="open",
            AREA="Alwaye",
            ISSUE="LOS / Link down",
            PLAN="BIZ",
        ),
        _base_row(TICKET_ID=""),  # MISSING_TICKET_ID
        _base_row(TICKET_ID="TB1"),  # DUPLICATE_IN_FILE
        _base_row(TICKET_ID="TB4", ISSUE="TEST"),  # NON_TICKET_TEST_ROW
        _base_row(TICKET_ID="TB5", ISSUE="INSTALLATION"),  # OUT_OF_SCOPE_INSTALLATION
        _base_row(TICKET_ID="TB6", ISSUE="BILLING"),  # OUT_OF_SCOPE_BILLING
        _base_row(TICKET_ID="TB7", ISSUE="MYSTERY_FAULT"),  # UNKNOWN_ISSUE_CATEGORY
        _base_row(TICKET_ID="TB8", CREATED="not-a-date"),  # INVALID_CREATED_TIMESTAMP
        _base_row(TICKET_ID="TB9", CLOSED="bad-close-date"),  # INVALID_CLOSED_TIMESTAMP
        _base_row(TICKET_ID="TB10", CREATED="12-02-2026 17:56", CLOSED="12-02-2026 04:56"),  # CLOSED_BEFORE_CREATED
        _base_row(TICKET_ID="TB11", STATE="CANCELLED"),  # INVALID_STATE
        _base_row(TICKET_ID="TB12", CUST_ID=""),  # MISSING_CUSTOMER_ID
    ]
    raw_df = pd.DataFrame(rows)
    res = validate_tickets_dataframe(raw_df, source_file="synthetic.csv")

    assert res.rows_read == len(rows)
    assert res.rows_read == len(res.clean_df) + len(res.quarantine_df)
    assert len(res.clean_df) == 3

    assert "CUST_NAME" not in res.clean_df.columns and "PHONE" not in res.clean_df.columns
    assert "CUST_NAME" not in res.quarantine_df.columns and "PHONE" not in res.quarantine_df.columns

    areas = dict(zip(res.clean_df["ticket_id"], res.clean_df["area"]))
    issues = dict(zip(res.clean_df["ticket_id"], res.clean_df["issue_category"]))
    plans = dict(zip(res.clean_df["ticket_id"], res.clean_df["plan_group"]))
    assert areas["TB1"] == "Unallocated"
    assert areas["TB2"] == "KAKKANAD"
    assert areas["TB3"] == "ALUVA"
    assert issues["TB2"] == "NO INTERNET"
    assert issues["TB3"] == "LINK DOWN"
    assert plans["TB2"] == "HOME"
    assert plans["TB3"] == "BUSINESS"

    expected_reasons = {
        "MISSING_TICKET_ID",
        "DUPLICATE_IN_FILE",
        "NON_TICKET_TEST_ROW",
        "OUT_OF_SCOPE_INSTALLATION",
        "OUT_OF_SCOPE_BILLING",
        "UNKNOWN_ISSUE_CATEGORY",
        "INVALID_CREATED_TIMESTAMP",
        "INVALID_CLOSED_TIMESTAMP",
        "CLOSED_BEFORE_CREATED",
        "INVALID_STATE",
        "MISSING_CUSTOMER_ID",
    }
    assert set(res.quarantine_df["reason_code"]) == expected_reasons
