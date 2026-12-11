# CivicPulse – Initial Technical Design Document (Phase 1)

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Client:** Tarang Broadband Private Limited (Kochi, Thrissur, and Alappuzha)
- **Document Status:** Initial Design Proposal – **NOT APPROVED** (Pending Source Dataset Inspection and Client Clarifications D001–D007)

---

## 1. Project Scope

Phase 1 establishes a reproducible, auditable analytical foundation to evaluate broadband service complaints, repeat faults, first-time resolution (FTR), resolution vs. customer waiting times, and technician visits across Tarang Broadband's 22 area teams (~92,000 connections) over the 12-month reporting period (November 2025 – October 2026).

In-scope deliverables for Phase 1:
- Idempotent monthly ingestion and raw data preservation
- Structural and business validation with quarantine tracking
- Standardized Parquet storage and DuckDB dimensional analytical layer
- Centralized business measure definitions reproducible via SQL
- Interactive Streamlit analytics dashboard
- Management findings report (up to six charts and three recommendations)

Out-of-scope for Week 1:
- Live pipeline execution against client data, dashboard UI implementation, and real-time streaming ingestion.

---

## 2. Functional Requirements

The design addresses all requirements documented in [business_requirements.md](business_requirements.md), including:
- Independent, order-agnostic, idempotent ingestion of 12 monthly files
- Full row reconciliation (`rows_read = rows_loaded + rows_quarantined`)
- Quarantine of invalid rows with explicit reason codes
- Exclusion of installation tickets, billing tickets, and `TEST` records
- Standardization of missing area values to `Unallocated`
- Cross-channel deduplication within a 1-hour window
- Seven-day inclusive repeat-complaint detection by customer ID and issue group
- Separation of customer waiting time from active resolution time
- Single-command full pipeline rebuild from `data/raw/`
- Dashboard filtering (date, category, area), trends, and ranked tables

---

## 3. Non-Functional Requirements

- **Reproducibility:** Deterministic outputs; running the pipeline twice on the same inputs yields identical tables and metrics.
- **Auditability:** Every excluded, deduplicated, or quarantined row is traceable via batch logs and reason codes; all headline dashboard metrics are reproducible in SQL.
- **Security & Privacy:** Direct customer PII (names, phone numbers) never leaves `data/raw/`. No credentials or client datasets are committed to version control.
- **Maintainability:** Modular Python package (`src/civicpulse/`), externalized configuration (`config/settings.yaml`), and SQL-driven analytical layer (`sql/`).
- **Portability:** Containerized execution path via Docker and Python 3.11+ compatibility.

---

## 4. Technology Selection and Justification

| Layer | Technology | Justification |
| :--- | :--- | :--- |
| Language | Python 3.11+ | Mature data ecosystem, strong typing, broad library support |
| DataFrame Engine | Polars (primary) | High-throughput columnar processing, explicit schemas, low memory overhead |
| Validation | Pandera | Declarative schema contracts and row-level failure capture |
| Storage Format | Apache Parquet (`pyarrow`) | Columnar compression, schema preservation, zero-copy DuckDB integration |
| Analytical Engine | DuckDB | Fast embedded OLAP SQL over Parquet with window functions for 7-day repeat logic |
| Dashboard | Streamlit | Rapid, maintainable analytical UI backed directly by DuckDB/centralized measures |
| Testing | `pytest` | Standard unit and integration testing framework |
| Packaging & CI | Docker, GitHub Actions | Reproducible runtime environment and automated verification on push/PR |

---

## 5. Proposed System Architecture

*(Status: **PLANNED** – Not yet implemented)*

```text
Client Monthly Files (data/raw/)
        |
        v
Python Ingestion (Polars)
        |
        v
Raw Data Preservation (Immutable)
        |
        v
Structural and Business Validation (Pandera)
        |
        +------> Quarantined Records (data/quarantine/ + reason codes)
        |
        v
Validated Parquet Files (data/processed/)
        |
        v
DuckDB Analytical Layer (sql/)
        |
        +------> Dimension Tables
        +------> Fact Tables
        +------> Daily Aggregates
        |
        v
Centralized Business Measures
        |
        v
Streamlit Dashboard
        |
        v
Management Findings Report
```

---

## 6. Data Ingestion Design

*(Status: **PLANNED**)*

- **Source Discovery:** Scan `data/raw/` for monthly files (November 2025 – October 2026) and the SLA targets reference file.
- **Schema Adaptation (`PENDING` – D006):** Support a canonical internal field mapping so that format variations (specifically the October 2026 export) are normalized cleanly once inspected and confirmed.
- **Idempotency & Order Independence:** Each monthly batch is tagged with a deterministic batch/month identifier and source file checksum. Re-ingesting a month replaces or upserts only that month's partition/slice deterministically before downstream global transformations (such as cross-month 7-day repeat windows) recompute from the unified validated Parquet set.
- **PII Stripping at Boundary:** Customer names and phone numbers are dropped immediately upon reading into memory and are never persisted to `data/processed/`, `data/quarantine/` (unless masked/excluded—exact quarantine PII policy `PENDING` verification so PII does not leak into quarantine files), or DuckDB.

---

## 7. Data Validation Design

*(Status: **PLANNED**)*

Validation runs in two stages using Pandera and deterministic business checks:
1. **Structural Validation:** Verify expected columns (after schema adapter), data types, non-null primary identifiers (`ticket_id`, `customer_id`), and parseable timestamps.
2. **Domain & Consistency Validation:**
   - Timestamp ordering (e.g., resolution timestamp must not precede creation timestamp).
   - Recognized ticket/issue categories (once mapped under `D002`).
   - Non-negative technician visit counts.
   - Explicit routing of excluded categories (Installation, Billing, `TEST`) so they are counted in reconciliation without polluting fault metrics.

---

## 8. Data Quarantine Strategy

*(Status: **PLANNED**)*

- Records failing structural or critical business checks are written to `data/quarantine/` partitioned by ingestion batch/month.
- Every quarantined record includes:
  - Source file name and row reference
  - Quarantine reason code and human-readable description
  - Ingestion timestamp
- **Privacy Guardrail:** Direct PII fields must be excluded or redacted before writing quarantined rows so that `BR-08` (no PII outside `data/raw/`) holds universally.
- **Reconciliation Guarantee:** For every batch, `rows_read == rows_loaded_for_analytics + rows_excluded_by_rule + rows_deduplicated + rows_quarantined` (all non-loaded buckets tracked explicitly so `rows_read = rows_loaded + rows_set_aside`).

---

## 9. Data Storage Design

- **`data/raw/`:** Read-only landing zone for authorized monthly client exports and reference tables. Never modified by pipeline code (`BR-09`).
- **`data/processed/`:** Validated, PII-free, standardized Parquet datasets partitioned logically (e.g., by reporting month), plus the generated DuckDB analytical database file (`civicpulse.duckdb`).
- **`data/quarantine/`:** Quarantined records with reason codes and batch reconciliation audit logs.
- All data artifacts remain local and excluded from Git via `.gitignore`.

---

## 10. DuckDB Analytical Model

*(Status: **PLANNED**)*

DuckDB serves as the single analytical SQL engine reading validated Parquet files and materializing views/tables defined under `sql/`:
1. `sql/schema.sql` – Core analytical schema definitions and staging views.
2. `sql/dimensions.sql` – Conformed dimension tables.
3. `sql/facts.sql` – Ticket-level fact table with repeat-complaint linkage and deduplication flags.
4. `sql/daily_aggregates.sql` – Pre-aggregated daily analytical table by area and fault group.

Because repeat windows (7 days) and multi-channel deduplication (1 hour) can span month boundaries (e.g., a ticket on the 30th followed by another on the 2nd of the next month), these cross-ticket window calculations are executed across the unified validated dataset in DuckDB/transformation rather than inside isolated single-month slices.

---

## 11. Fact and Dimension Tables (Conceptual Design)

*(Conceptual level only; physical column names are **PENDING** source schema inspection.)*

### Dimension Tables (Conceptual)
- **`dim_date`:** Calendar attributes (date, month, week, day-of-week) covering November 2025 – October 2026.
- **`dim_area`:** Operational area teams (22 teams across Kochi, Thrissur, Alappuzha) plus the `Unallocated` member (`BR-06`).
- **`dim_fault_group`:** Mapping from granular raw issue types to approved common fault groups (`PENDING` – D002).
- **`dim_sla_target`:** Issue-type and plan-wise resolution SLA targets (`PENDING` – D007).

### Fact Table (Conceptual)
- **`fact_tickets`:**
  - **Grain:** One deduplicated qualifying service fault ticket (`BR-04`, `BR-05`, `BR-07` applied).
  - **Conceptual Keys:** Ticket key, analytical customer ID (`BR-08`), area key, fault group key, created date key, resolved/closed date key (`PENDING` – D001).
  - **Conceptual Attributes & Flags:** Channel, repeat-complaint flag (7-day inclusive window within customer + fault group, `BR-02`, `BR-03`), parent/prior ticket reference, first-time resolution (FTR) flag (`PENDING` provisional window rule – D004), outage indicator (`PENDING` – D005).
  - **Conceptual Measures:** Active resolution duration, customer waiting duration (`PENDING` source availability – D003), technician visit count, SLA breach flag.

---

## 12. Daily Aggregation Strategy

*(Status: **PLANNED**)*

`agg_daily_service_performance` (via `sql/daily_aggregates.sql`) summarizes `fact_tickets` at the grain of:
- **Date** x **Area** x **Fault Group**

Pre-computed daily additive components (total tickets, repeat tickets, FTR-eligible tickets, FTR-achieved tickets, total technician visits, repeat-attributable technician visits, resolution duration sums/counts, waiting duration sums/counts) enable fast Streamlit filtering across arbitrary date ranges without distorting averages or ratios (ratios are always computed from summed numerators and denominators).

---

## 13. Centralized Measure Definitions

*(Status: **PLANNED**)*

All KPIs will be defined once in a centralized analytics/SQL layer (`src/civicpulse/analytics/` backed by DuckDB SQL) and reused across the dashboard, validation checks, and management report:
- **Total Qualifying Fault Tickets**
- **Repeat Complaint Count & Repeat Rate (%)**
- **First-Time Resolution (FTR) Count & Rate (%)** (provisional flag logic `PENDING` – D004)
- **Mean / Median Resolution Time** (`PENDING` stop-clock rule – D001)
- **Mean / Median Customer Waiting Time** (`PENDING` data availability – D003)
- **Technician Visits Attributable to Repeat Complaints**
- **Simulated Technician Visit Savings:** Visits saved if the 5 worst-performing areas (by repeat rate / repeat visits per ticket) achieved the overall network average (`PENDING` exact normalization basis confirmation during implementation).

Every key figure surfaced in the Streamlit UI must map to a documented, inspectable SQL query.

---

## 14. Streamlit Dashboard Design

*(Status: **PLANNED**)*

Planned structure for the Streamlit application (`src/civicpulse/dashboard/`):
- **Global Sidebar Filters:** Date range, operational area, fault category/group, and provisional-period toggle (if applicable under D004).
- **Executive Overview:** KPI cards aligned with centralized measures and SQL-verified definitions.
- **Area & Fault Breakdown:** Ranked tables highlighting top repeat-generating areas and fault groups.
- **Trend Analysis:** Monthly/daily trends for repeat complaint rate, FTR rate, and resolution vs. waiting times.
- **Technician Visit Impact View:** Breakdown of repeat-driven technician visits and the "top 5 worst areas vs. average" savings analysis.

---

## 15. Testing Strategy

- **Week 1 (Current):** Minimal package import smoke test (`tests/unit/test_package_import.py`) executed via `pytest` and GitHub Actions.
- **Phase 1 Implementation (Planned):**
  - **Unit Tests:** Deterministic synthetic fixtures testing 7-day inclusive boundary conditions, 1-hour multi-channel deduplication, `Unallocated` area coercion, exclusion filters, and PII stripping.
  - **Integration Tests:** End-to-end pipeline rebuild from synthetic raw files verifying `rows_read = rows_loaded + rows_quarantined`, order independence, double-load idempotency, and DuckDB-vs-dashboard measure parity.

---

## 16. Reproducibility

- Single-command pipeline entry point (planned under `scripts/` or CLI module) to rebuild Parquet, DuckDB tables, and aggregates cleanly from `data/raw/`.
- Pinned compatible dependency baseline in `requirements.txt` and containerized runtime via `Dockerfile` / `docker-compose.yml`.
- Deterministic sorting and tie-breaking for deduplication and repeat-chain assignment.

---

## 17. Privacy and Security

- Customer names, phone numbers, and other direct PII are restricted strictly to `data/raw/`.
- `data/raw/`, `data/processed/`, `data/quarantine/`, `reports/`, `.env`, and all `.csv`/`.parquet`/`.duckdb`/`.zip` files are excluded from Git via `.gitignore`.
- No secrets, API keys, or client data files are embedded in source code, Dockerfiles, or CI workflows.

---

## 18. Deployment Approach

- Local development via Python 3.11 virtual environment (`requirements.txt`).
- Reproducible containerized execution via `Dockerfile` and `docker-compose.yml` mounting local `data/` and `reports/` volumes at runtime (no client data baked into container images).

---

## 19. Risks and Dependencies

| Risk / Dependency | Impact | Mitigation |
| :--- | :--- | :--- |
| Delay in client clarifications (D001–D007) | Blocks finalization of repeat, FTR, and SLA rules | Documented in `decision_log.md` and `client_questions.md`; keep rules configurable |
| Missing `AWAITING CUSTOMER` history (D003) | Cannot compute genuine customer waiting time | Do not fabricate durations; report limitation explicitly if absent |
| October 2026 export schema drift (D006) | Ingestion failure or misaligned metrics | Build explicit schema adapter after inspecting authorized file and client answer |
| Accidental PII exposure | Confidentiality breach | Strip PII at ingestion boundary; enforce `.gitignore` and pre-commit checks |

---

## 20. Open Business Decisions

All seven open decisions are tracked in [decision_log.md](decision_log.md) with status `PENDING CLIENT CONFIRMATION`:
- **D001:** Resolution timestamp (`RESOLVED` vs `CLOSED`) – `PENDING`
- **D002:** Issue group mapping – `PENDING`
- **D003:** Customer waiting time history availability – `PENDING`
- **D004:** Provisional FTR handling for incomplete 7-day windows – `PENDING`
- **D005:** Area-wide outage treatment – `PENDING`
- **D006:** October 2026 export format changes – `PENDING`
- **D007:** SLA mapping completeness – `PENDING`
