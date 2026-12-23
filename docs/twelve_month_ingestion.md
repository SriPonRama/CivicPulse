# CivicPulse – Twelve-Month Ingestion Orchestration Guide

- **Module:** `src/civicpulse/ingestion/orchestrator.py`
- **Underlying Single-File Loader:** `src/civicpulse/ingestion/loader.py`
- **Validation Contract:** `src/civicpulse/validation/rules.py`

---

## 1. Overview

`orchestrator.py` coordinates multi-month batch ingestion across Tarang Broadband's twelve monthly exports (November 2025 through October 2026) on top of the existing `ingest_month_file()` loader without modifying teammate-owned modules, validation rules, or DuckDB business tables.

Key guarantees:
- **Arbitrary Input Order:** Files may be supplied in any order (forward, reverse, or unsorted). Validated inputs are executed in canonical `(reporting_month, source_file)` order for deterministic output.
- **Reporting-Month Identification:** Uses explicit `MonthlyFileSpec(path, reporting_month)` metadata when provided; otherwise inspects parsed `CREATED` timestamps (`YYYY-MM`) via `civicpulse.validation.rules.parse_timestamp`, falling back to `TB_tickets_YYYY_MM.csv` when a file has zero valid `CREATED` timestamps and rejecting mismatches.
- **Duplicate Month Prevention:**
  - Duplicate inputs mapping to the same reporting month within one batch are skipped cleanly as `SKIPPED_DUPLICATE_MONTH`.
  - Months already recorded as `SUCCESS` or `RELOADED` (or present in `tickets_clean`) are skipped on repeat runs (`SKIPPED_ALREADY_LOADED`) unless `--allow-reprocess` (`allow_reprocess=True`) is passed.
- **Cross-Month / Cross-File `ticket_id` Collision Protection:** Before invoking `ingest_month_file()`, the orchestrator validates the incoming CSV in memory (read-only) and checks for `ticket_id` collisions against existing records in `tickets_clean` from other `source_file`s. Both **exact duplicates** and **conflicting duplicates** block the incoming file (`status = FAILED`) before `loader.py` runs, preserving all previously committed records and row reconciliation.
- **Failure Isolation & Recovery:** A failed monthly file does not abort valid sibling months, does not corrupt previously committed months, and is recorded as `FAILED` (never marked complete) so subsequent recovery runs pick it up automatically.
- **Completeness Exit Status:** The CLI returns exit code `0` only when zero months fail **and** all twelve expected reporting months (`2025-11` through `2026-10`) are covered; otherwise it returns `1`.

---

## 2. How to Provide the Twelve Monthly Files

> **Note:** Actual Tarang Broadband monthly CSV files have **not** been supplied in this repository. Never commit raw CSVs to Git (`data/raw/*.csv` is ignored via `.gitignore`).

Place the authorized monthly CSV files locally under `data/raw/` using the `TB_tickets_20*.csv` naming pattern (for example `TB_tickets_2025_11.csv` through `TB_tickets_2026_10.csv`). Non-ticket CSVs such as `TB_tickets_targets.csv` in `data/raw/` are ignored by `--all-dir`.

Expected raw columns based on `src/civicpulse/validation/rules.py` and `docs/design.md`:
- **Required columns:** `TICKET_ID`, `CREATED`, `ISSUE`, `STATE`, `CUST_ID`
- **Optional columns supported by `rules.py`:** `CLOSED`, `AREA`, `VIA`, `PLAN`
- **PII columns stripped immediately on read (never persisted):** `CUST_NAME`, `PHONE`

If an authorized monthly export uses a non-standard filename, supply it via `--files` (inferred from `CREATED` timestamps) or pass explicit metadata in Python via `MonthlyFileSpec(path=Path(...), reporting_month="2026-10")`.

---

## 3. Running Batch Ingestion

Ensure `src` is on `PYTHONPATH` (for example `$env:PYTHONPATH = "src"` in Windows PowerShell, or `PYTHONPATH=src` on Linux/macOS) when invoking the module directly outside `pytest`:

### Option A: CLI (Directory of `TB_tickets_20*.csv` Files)

```powershell
$env:PYTHONPATH = "src"
python -m civicpulse.ingestion.orchestrator --all-dir data/raw
```

### Option B: CLI (Explicit File List in Arbitrary Order)

```powershell
$env:PYTHONPATH = "src"
python -m civicpulse.ingestion.orchestrator --files data/raw/TB_tickets_2026_10.csv data/raw/TB_tickets_2025_11.csv
```

### Option C: CLI (Explicit Database Path or Reprocess Mode)

```powershell
$env:PYTHONPATH = "src"
python -m civicpulse.ingestion.orchestrator --all-dir data/raw --db data/processed/civicpulse.duckdb --allow-reprocess
```

### Option D: Python API

```python
from pathlib import Path
from civicpulse.ingestion.orchestrator import MonthlyFileSpec, ingest_twelve_months

summary = ingest_twelve_months(
    files=[
        Path("data/raw/TB_tickets_2025_11.csv"),
        MonthlyFileSpec(path=Path("data/raw/october_export.csv"), reporting_month="2026-10"),
    ]
)
print(summary.format_summary())
```

---

## 4. Verification Queries and Acceptance Checks

### 4.1 Verify All Twelve Months

1. **Clean table coverage (`tickets_clean`):**
   ```sql
   SELECT ticket_month, COUNT(*) AS row_count
   FROM tickets_clean
   GROUP BY ticket_month
   ORDER BY ticket_month;
   ```
   Confirm all 12 expected months (`2025-11` through `2026-10`) are present.

2. **Successful monthly loads vs. orchestration attempt history:**
   - **`run_log` (primary loader log):** Records one row per committed `ingest_month_file()` execution (`source_file`, `rows_read`, `rows_loaded`, `rows_set_aside`, `duration_sec`, `loaded_at`). A clean 12-month full-batch run yields exactly 12 rows (`1` per monthly source file).
   - **`orchestration_run_log` (attempt-history log):** Preserves the full audit trail across batches, including `SUCCESS`, `RELOADED`, `FAILED`, `SKIPPED_ALREADY_LOADED`, and `SKIPPED_DUPLICATE_MONTH` attempts. Do **not** delete failed, skipped, or retry history to force row counts to equal 12; instead filter completed monthly loads by `status IN ('SUCCESS', 'RELOADED')`:
   ```sql
   SELECT reporting_month, source_file, status, run_id, recorded_at
   FROM orchestration_run_log
   WHERE status IN ('SUCCESS', 'RELOADED')
   ORDER BY reporting_month, recorded_at;
   ```

### 4.2 Verify Forward vs. Reverse Order Equivalence

Run two independent batches against separate DuckDB databases (one in chronological order, one in reverse order) and compare:
- `COUNT(*)` in `tickets_clean` and `tickets_quarantine`
- Per-month counts (`SELECT ticket_month, COUNT(*) FROM tickets_clean GROUP BY ticket_month ORDER BY ticket_month`)
- `COUNT(DISTINCT ticket_id)` in `tickets_clean`
- Ordered business-table snapshots (`ORDER BY ticket_id` and `ORDER BY quarantine_id`)

### 4.3 Verify Zero Duplicate Keys

Run the explicit duplicate-key check against `tickets_clean`:

```sql
SELECT ticket_id, COUNT(*)
FROM tickets_clean
GROUP BY ticket_id
HAVING COUNT(*) > 1;
```

This query must return **zero rows**, and `SELECT COUNT(*), COUNT(DISTINCT ticket_id) FROM tickets_clean;` must show identical counts alongside the `PRIMARY KEY (ticket_id)` constraint on `tickets_clean`.

---

## 5. Remaining Limitations and Client-Data Dependencies

1. **Client Datasets Not Supplied (Synthetic Verification Only):** Automated tests in `tests/integration/test_twelve_month_orchestration.py` verify all acceptance criteria using **synthetic fixtures only**. Real client-data acceptance cannot be claimed until Tarang Broadband's twelve monthly CSVs are supplied and tested.
2. **Cross-Month Collision Resolution Rule Pending Client Confirmation:** Because `loader.py` overwrites matching `ticket_id`s across files, the orchestrator currently **blocks** any incoming file containing cross-file exact or conflicting `ticket_id`s before `loader.py` executes, preventing silent data loss until Tarang Broadband confirms whether cross-month keys represent valid updates or duplicate/erroneous records.
3. **October 2026 Schema Drift (Decision D006):** If the actual October 2026 export renames or omits any required column (`TICKET_ID`, `CREATED`, `ISSUE`, `STATE`, `CUST_ID`), the orchestrator marks that month `FAILED` until an approved column mapping is confirmed.
