# CivicPulse – Week 4 PII & Single-Command Rebuild Verification Note

**Verified By:** Suriya Prakash R M  
**Date:** 2026-12-30  
**Scope:** Confirm zero personal data appears outside `data/raw/` and verify full DuckDB + Parquet rebuild via one command.

---

## 1. Personal Data (PII) Search & Audit

### Restricted Fields Checked
Per [docs/business_requirements.md](business_requirements.md) (`BR-08`), [docs/design.md](design.md), and raw CSV headers in `data/raw/TB_tickets_2025_11.csv` – `TB_tickets_2026_10.csv`:
- `CUST_NAME` (customer name)
- `PHONE` (phone number)
- Variant/contact patterns checked: `CUSTOMER_NAME`, `MOBILE`, `EMAIL`, `ADDRESS`, `CONTACT`, 10-digit phone numbers (`\b\d{10}\b`), email patterns, and all `81` distinct `CUST_NAME` and `33,930` distinct `PHONE` values present in `data/raw/`.

### Locations Searched & Result

| Target | What Was Checked | Result |
| :--- | :--- | :--- |
| **Source Code (`src/`, `sql/`, `scripts/`)** | Grep for PII column names and identifier flows | **PASS** — `CUST_NAME` and `PHONE` appear only in `PII_COLUMNS = ("CUST_NAME", "PHONE")` in `src/civicpulse/validation/rules.py`, where `_strip_pii()` drops them immediately upon reading raw CSVs. |
| **DuckDB Tables (`data/processed/civicpulse.duckdb`)** | Schema + full-value scan across all 9 tables (`run_log`, `tickets_clean`, `tickets_quarantine`, `dim_targets`, `dim_categories`, `dim_areas`, `dim_calendar`, `fact_tickets`, `daily_ticket_summary`) | **PASS** — Zero PII columns and zero leaked customer names, phone numbers, addresses, or emails. |
| **Parquet Exports (`data/processed/*.parquet`, `data/quarantine/*.parquet`)** | Schema + full-value scan across all 8 Parquet files | **PASS** — Zero PII columns and zero leaked raw personal values. |
| **Dashboard & Report (`src/civicpulse/dashboard/app.py`, `src/civicpulse/analytics/report.py`)** | Aggregated KPI summary and Markdown report output scan | **PASS** — Surfaces only aggregate metrics and `customer_id`-level counts; zero personal fields or values exposed. |

---

## 2. Clean-Slate Single-Command Pipeline Rebuild Check

### Procedure
1. Deleted generated analytical database and Parquet artifacts:
   ```bash
   rm -f data/processed/civicpulse.duckdb data/processed/*.parquet data/quarantine/*.parquet
   ```
2. Rebuilt the entire analytical pipeline from `data/raw/` using one command:
   ```bash
   .venv/bin/python scripts/run_pipeline.py
   ```

### Rebuild Results
- **Exit Status:** `0` (completed with zero errors)
- **Row Reconciliation (`run_log`):** 12 monthly runs, `rows_read = 34,760`, `rows_loaded = 29,608`, `rows_set_aside = 5,152` (`rows_read == rows_loaded + rows_set_aside` holds for every file).
- **Rebuilt DuckDB & Parquet Tables:**
  - `tickets_clean`: `29,608` rows
  - `tickets_quarantine`: `5,152` rows
  - `run_log`: `12` rows
  - `dim_targets`: `6` rows
  - `dim_categories`: `6` rows
  - `dim_areas`: `16` rows
  - `dim_calendar`: `373` rows
  - `fact_tickets`: `29,608` rows
  - `daily_ticket_summary`: `33,627` rows

---

## 3. Automated Test Verification

Added automated integration test [tests/integration/test_pii_and_rebuild.py](../tests/integration/test_pii_and_rebuild.py) (`test_clean_slate_one_command_rebuild_and_zero_pii`) and ran the full suite:

```bash
.venv/bin/pytest -v -s
```

- **Result:** `31 passed` (zero failures, zero errors).
