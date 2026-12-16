# CivicPulse Release 1.0 — Design Document

**Client:** Tarang Broadband Private Limited, Kochi  
**Project Code:** CivicPulse, Release 1.0 (Phase 1: Data Foundation & Service Analytics)  
**BRD Reference:** `LV/DEL/BRD/2026-123` (v1.0)  
**Status:** Ready for Mentor & Client Contact Approval (Day 7 Gate)

---

## 1. Architecture & Reproducibility Overview

- **Stack:** Python (`duckdb`, `polars`, `pandas`, `pandera`, `pytest`), DuckDB over Parquet (`data/processed/`, `data/quarantine/`), Streamlit dashboard (`src/civicpulse/dashboard/`).
- **Idempotency Guarantee:** Monthly CSVs (`TB_tickets_YYYY_MM.csv`) are loaded inside DuckDB transactions keyed by `source_file` and `ticket_id`. Re-loading any month replaces that file's prior rows deterministically so row counts remain identical (`tests/test_repeat_load.py`).
- **Privacy / PII Guardrail (BRD A.3 & 11.9):** `CUST_NAME` and `PHONE` are stripped immediately when reading raw CSVs and never enter DuckDB tables, Parquet files, quarantine tables, logs, or reports.
- **Accountability Invariant (BRD R6):** For every monthly file, `rows_read == rows_loaded + rows_set_aside`.

---

## Tables

Every DuckDB table and staging structure in `data/processed/civicpulse.duckdb` is listed below with its exact columns:

- **Raw staging view (`raw_tickets_stage`, transient during ingestion; never persisted with PII):**
  - `TICKET_ID` (`VARCHAR`) — Raw help-desk ticket identifier
  - `CREATED` (`VARCHAR`) — Raw ticket creation timestamp string
  - `CLOSED` (`VARCHAR`) — Raw ticket closure timestamp string (blank if open)
  - `ISSUE` (`VARCHAR`) — Raw fault/request category string
  - `AREA` (`VARCHAR`) — Raw service area name
  - `STATE` (`VARCHAR`) — Raw ticket status string
  - `VIA` (`VARCHAR`) — Reporting channel (`PHONE`, `APP`, `WHATSAPP`)
  - `CUST_ID` (`VARCHAR`) — Pseudonymous customer connection identifier (`CUST_NAME` and `PHONE` are dropped on read)
  - `PLAN` (`VARCHAR`) — Raw subscription plan (`HOME`, `Home 100`, `HOME 300`, `BIZ`, `Business`)

- **Rejects / quarantine table (`tickets_quarantine` — rows set aside with `reason_code`, never dropped):**
  - `quarantine_id` (`VARCHAR`, PRIMARY KEY) — Deterministic key `<source_file>:<row_number>`
  - `source_file` (`VARCHAR`) — Originating monthly CSV filename
  - `row_number` (`INTEGER`) — 1-based row index in the source CSV
  - `ticket_id` (`VARCHAR`) — Raw ticket ID if present
  - `created_raw` (`VARCHAR`) — Raw creation string for auditability
  - `closed_raw` (`VARCHAR`) — Raw closure string for auditability
  - `issue_raw` (`VARCHAR`) — Raw issue label for auditability
  - `area_raw` (`VARCHAR`) — Raw area string for auditability
  - `state_raw` (`VARCHAR`) — Raw state string for auditability
  - `reason_code` (`VARCHAR`) — Machine-readable rejection/exclusion code (see Section 3)
  - `quarantined_at` (`TIMESTAMP`) — UTC timestamp when set aside

- **Run log table (`run_log` — audit log for every monthly load):**
  - `run_id` (`VARCHAR`, PRIMARY KEY) — Unique ingestion execution ID
  - `source_file` (`VARCHAR`) — Loaded CSV filename
  - `rows_read` (`INTEGER`) — Total data rows read from CSV
  - `rows_loaded` (`INTEGER`) — Valid fault rows loaded into `tickets_clean`
  - `rows_set_aside` (`INTEGER`) — Invalid or out-of-scope rows written to `tickets_quarantine`
  - `duration_sec` (`DOUBLE`) — Execution time in seconds
  - `loaded_at` (`TIMESTAMP`) — UTC completion timestamp

- **Clean staged tickets table (`tickets_clean` — validated fault tickets):**
  - `ticket_id` (`VARCHAR`, PRIMARY KEY) — Unique fault ticket reference
  - `created_at` (`TIMESTAMP`) — Parsed creation timestamp
  - `closed_at` (`TIMESTAMP`, NULLABLE) — Parsed close timestamp (`NULL` if still open)
  - `issue_category` (`VARCHAR`) — Canonical fault category (`NO INTERNET`, `LINK DOWN`, `ONT FAULT`, `SLOW SPEED`, `WIFI ISSUE`, `FREQUENT DISCONNECTION`)
  - `issue_raw` (`VARCHAR`) — Original issue text before normalization
  - `area` (`VARCHAR`) — Canonical service area (`Unallocated` if blank)
  - `state` (`VARCHAR`) — Normalized status (`OPEN`, `CLOSED`, `RESOLVED`, `AWAITING CUSTOMER`)
  - `channel` (`VARCHAR`) — Normalized intake channel
  - `customer_id` (`VARCHAR`) — Non-PII customer connection ID
  - `plan_group` (`VARCHAR`) — Normalized SLA plan tier (`HOME`, `BUSINESS`, `UNKNOWN`)
  - `plan_raw` (`VARCHAR`) — Original plan text
  - `ticket_month` (`VARCHAR`) — `YYYY-MM` cohort derived from `created_at`
  - `source_file` (`VARCHAR`) — Originating monthly CSV filename
  - `loaded_at` (`TIMESTAMP`) — UTC load timestamp

- **Fact table (`fact_tickets` — analytical fault fact with SLA & 7-day repeat flags):**
  - `ticket_id` (`VARCHAR`) — Primary fault ticket key
  - `created_at` (`TIMESTAMP`) — Fault creation timestamp
  - `closed_at` (`TIMESTAMP`) — Fault close timestamp (`NULL` if open)
  - `ticket_date` (`DATE`) — Creation calendar date
  - `ticket_month` (`VARCHAR`) — `YYYY-MM` reporting month
  - `issue_category` (`VARCHAR`) — Foreign key to `dim_categories`
  - `area` (`VARCHAR`) — Foreign key to `dim_areas`
  - `state` (`VARCHAR`) — Current ticket state
  - `channel` (`VARCHAR`) — Intake channel
  - `customer_id` (`VARCHAR`) — Customer connection ID
  - `plan_group` (`VARCHAR`) — `HOME`, `BUSINESS`, or `UNKNOWN`
  - `resolution_hours` (`DOUBLE`) — `(closed_at - created_at)` in hours (`NULL` if open)
  - `sla_target_hours` (`INTEGER`) — Allowed resolution hours from `dim_targets`
  - `within_sla` (`BOOLEAN`) — `TRUE` if closed within `sla_target_hours`
  - `is_repeat_7d` (`BOOLEAN`) — `TRUE` if same `customer_id` raised same `issue_category` within prior 7 days inclusive
  - `prev_ticket_id` (`VARCHAR`) — Preceding ticket ID in a 7-day repeat chain (`NULL` if first complaint)

- **Dimension tables:**
  - `dim_areas`: `area_name` (`VARCHAR`), `is_unallocated` (`BOOLEAN`)
  - `dim_categories`: `issue_category` (`VARCHAR`), `home_sla_hours` (`INTEGER`), `business_sla_hours` (`INTEGER`), `is_in_scope` (`BOOLEAN`)
  - `dim_calendar`: `calendar_date` (`DATE`), `year` (`INTEGER`), `month_num` (`INTEGER`), `ticket_month` (`VARCHAR`), `day_of_week` (`VARCHAR`), `week_ending` (`DATE`)
  - `dim_targets`: `issue_category` (`VARCHAR`), `home_hrs` (`INTEGER`), `business_hrs` (`INTEGER`)

- **Daily summary table (`daily_ticket_summary` — daily opened, closed, and end-of-day open backlog by category and area):**
  - `summary_date` (`DATE`) — Calendar date
  - `issue_category` (`VARCHAR`) — Canonical fault category
  - `area` (`VARCHAR`) — Canonical area name (including `Unallocated`)
  - `tickets_opened` (`INTEGER`) — Tickets created on `summary_date`
  - `tickets_closed` (`INTEGER`) — Tickets closed on `summary_date`
  - `tickets_open_eod` (`INTEGER`) — Tickets open at end of `summary_date`

---

## 3. Row-Check Reason Codes

Every row failing validation or excluded by agreed client scope is preserved in `tickets_quarantine` with one of the following `reason_code` values:

| Reason Code | One-Line Meaning |
| :--- | :--- |
| `MISSING_TICKET_ID` | Row has an empty or missing `TICKET_ID` and cannot be uniquely tracked. |
| `DUPLICATE_IN_FILE` | `TICKET_ID` already appeared earlier in the same monthly CSV export (e.g., dual-channel log). |
| `NON_TICKET_TEST_ROW` | `ISSUE` equals `TEST`, indicating a system test entry rather than a real customer fault. |
| `OUT_OF_SCOPE_INSTALLATION` | `ISSUE` equals `INSTALLATION`, which is excluded from fault analytics per BRD Section 5.2 & 11.4. |
| `OUT_OF_SCOPE_BILLING` | `ISSUE` equals `BILLING`, which is excluded from fault analytics per BRD Section 5.2 & 11.4. |
| `UNKNOWN_ISSUE_CATEGORY` | `ISSUE` does not map to any recognized Tarang Broadband fault category. |
| `INVALID_CREATED_TIMESTAMP` | `CREATED` value cannot be parsed into any supported timestamp format (`DD-MM-YYYY HH:MM`, `DD/MM/YY hh:mm AM/PM`, or ISO-8601). |
| `INVALID_CLOSED_TIMESTAMP` | Non-blank `CLOSED` value cannot be parsed into any supported timestamp format. |
| `CLOSED_BEFORE_CREATED` | `CLOSED` timestamp precedes `CREATED` timestamp, yielding an invalid negative duration. |
| `INVALID_STATE` | `STATE` is outside the allowed lifecycle values (`OPEN`, `CLOSED`, `RESOLVED`, `AWAITING CUSTOMER`). |
| `MISSING_CUSTOMER_ID` | `CUST_ID` is blank or missing, making 7-day repeat-complaint linkage impossible. |

---

## 4. Approval Sign-Off (Day 7 Gate)

| Role | Name | Status | Date |
| :--- | :--- | :--- | :--- |
| **Mentor (LogicVeda)** | Chandan Mishra | Pending Review | — |
| **Client Contact (Tarang Broadband)** | Anoop Menon | Pending Review | — |
| **Contributor / Intern** | Suriya Prakash R M | Submitted | 2026-12-16 |
