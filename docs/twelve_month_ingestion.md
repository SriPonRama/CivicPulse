# CivicPulse – Twelve-Month Ingestion Orchestration Guide

**Module:** `src/civicpulse/ingestion/orchestrator.py`  
**Underlying Single-File Loader:** `src/civicpulse/ingestion/loader.py`  
**Validation Contract:** `src/civicpulse/validation/rules.py`

---

## 1. Overview

`orchestrator.py` coordinates multi-month batch ingestion across Tarang Broadband's twelve monthly exports (November 2025 through October 2026) on top of the existing `ingest_month_file()` loader without modifying existing teammate modules, validation rules, or DuckDB business tables.

Key guarantees:
- **Arbitrary Input Order:** Files may be supplied in any order (forward, reverse, or unsorted). Validated inputs are executed in canonical `(reporting_month, source_file)` order for deterministic output.
- **Reporting-Month Identification:** Uses explicit `MonthlyFileSpec(path, reporting_month)` metadata when provided, otherwise inspects parsed `CREATED` timestamps (`YYYY-MM`) using `civicpulse.validation.rules.parse_timestamp`, falling back to the existing `TB_tickets_YYYY_MM.csv` pattern from `loader.py` when a file has zero valid `CREATED` timestamps.
- **Duplicate Month Prevention:**
  - Duplicate inputs mapping to the same reporting month within one batch are skipped cleanly as `SKIPPED_DUPLICATE_MONTH`.
  - Months already recorded as `SUCCESS` or `RELOADED` (or present in `tickets_clean`) are skipped on repeat runs (`SKIPPED_ALREADY_LOADED`) unless `--allow-reprocess` (`allow_reprocess=True`) is explicitly passed.
- **Zero Duplicate Business Rows on Retry:** Even with `allow_reprocess=True`, `ingest_month_file()` replaces rows transactionally by `source_file` and `ticket_id`.
- **Failure Isolation & Recovery:** A failed monthly file does not abort valid sibling months, does not corrupt previously committed months, and is recorded as `FAILED` (never marked complete) so subsequent recovery runs pick it up automatically.
- **Auditable Run Logs:** Preserves `run_log` for committed `loader.py` executions and records every batch attempt (`SUCCESS`, `RELOADED`, `FAILED`, `SKIPPED_ALREADY_LOADED`, `SKIPPED_DUPLICATE_MONTH`) in `orchestration_run_log`.

---

## 2. How to Provide the Twelve Monthly Files

> **Note:** Actual Tarang Broadband monthly CSV files have **not** been supplied in this repository. Never commit raw CSVs to Git (`data/raw/*.csv` is ignored via `.gitignore`).

Place the authorized monthly CSV files locally under `data/raw/` (or another local directory outside version control).

Expected raw columns based on `src/civicpulse/validation/rules.py` and `docs/design.md`:
- **Required columns:** `TICKET_ID`, `CREATED`, `ISSUE`, `STATE`, `CUST_ID`
- **Optional columns supported by `rules.py`:** `CLOSED`, `AREA`, `VIA`, `PLAN`
- **PII columns stripped immediately on read (never persisted):** `CUST_NAME`, `PHONE`

If a monthly export uses a non-standard filename (or differs from `TB_tickets_YYYY_MM.csv`), the orchestrator determines the reporting month from the `CREATED` timestamps, or you can pass explicit metadata in Python via `MonthlyFileSpec(path=Path(...), reporting_month="2026-10")`.

---

## 3. Running Batch Ingestion

Ensure `src` is on `PYTHONPATH` (for example `$env:PYTHONPATH = "src"` in Windows PowerShell, or `PYTHONPATH=src` on Linux/macOS) when invoking the module directly outside `pytest`:

### Option A: CLI (Directory of Monthly CSVs)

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

## 4. Known Limitations Pending Client Data & Clarifications

1. **Client Datasets Not Supplied:** Twelve-month integration tests (`tests/integration/test_twelve_month_orchestration.py`) verify orchestration behaviour using synthetic fixtures only. No actual Tarang Broadband records have been loaded.
2. **October 2026 Schema Drift (Decision D006):** If the actual October 2026 export renames or omits any of `TICKET_ID`, `CREATED`, `ISSUE`, `STATE`, or `CUST_ID`, the orchestrator safely marks that month `FAILED` until a confirmed column mapping is approved by the client and teammate validation rules are updated.
3. **Cross-Month Spillover / Ticket Updates:** If two different monthly files contain the same `ticket_id`, `loader.py` overwrites the older record with the later-executed file to satisfy the `PRIMARY KEY (ticket_id)` constraint in `tickets_clean`. Ordering a batch chronologically (`(reporting_month, source_file)`) keeps batch runs deterministic, while `cross_file_duplicate_keys_overwritten` surfaces any key overlaps in `BatchIngestSummary`.
