# CivicPulse – Phase 1: Data Foundation and Service Analytics

## 1. Project Title

**CivicPulse – Phase 1: Data Foundation and Service Analytics**

Internship Project – LogicVeda Technologies

---

## 2. Project Overview

CivicPulse is a service analytics platform designed to build a clean, auditable data foundation and analytical reporting layer for broadband service operations. Phase 1 focuses on establishing an end-to-end analytical architecture—from monthly ticket file ingestion and validation to dimensional modelling in DuckDB and interactive reporting in Streamlit—so operational leadership can trace repeat faults, resolution effectiveness, and technician dispatch demand.

---

## 3. Client Overview

- **Client:** Tarang Broadband Private Limited
- **Headquarters:** Kochi, Kerala
- **Service Regions:** Kochi, Thrissur, and Alappuzha
- **Operational Scale:** Approximately 92,000 broadband connections served by 22 area teams
- **Client Stakeholder:** Anoop Menon, Head of Customer Experience

---

## 4. Business Problem

Tarang Broadband suspects that support tickets are frequently closed before the underlying technical faults are resolved, leading customers to log repeat complaints within days. Current reporting fails to connect repeat tickets back to their root fault categories or quantify the operational cost of unresolved issues.

**Central Business Question:**

> "Which areas and fault types generate the most repeat complaints, and how many technician visits could be saved if the five worst-performing areas reached the average?"

---

## 5. Project Objectives

1. Preserve raw monthly client exports untouched while building an automated, reproducible analytical pipeline.
2. Enforce strict structural and business validation with explicit quarantine logging and full row reconciliation.
3. Model cleaned fault tickets into DuckDB fact, dimension, and daily aggregate tables backed by Parquet storage.
4. Centralize core service-quality measures (repeat complaints, first-time resolution, waiting vs. resolution time, and repeat technician visits) with SQL auditability.
5. Deliver an interactive Streamlit dashboard and a concise management findings report (maximum six charts and three recommendations).

---

## 6. Functional Requirements

- Independent loading of 12 monthly files (November 2025 – October 2026) in any order.
- Idempotent ingestion: loading a monthly file multiple times must not alter analytical outputs.
- Complete row accounting (`rows read = rows loaded + rows set aside`) with quarantine reason codes.
- Immutability of original raw files.
- Exclusion of installation tickets, billing tickets, and `TEST` records; standardization of missing areas to `Unallocated`.
- Cross-channel deduplication within one hour and 7-day inclusive repeat-complaint detection by customer ID and issue group.
- Centralized measure definitions reproducible via SQL queries.
- Streamlit dashboard supporting date, category, and area filters, trends, and ranked tables.
- Strict PII protection: customer names and phone numbers must never appear outside raw files.

Detailed requirements and acceptance criteria are documented in [docs/business_requirements.md](docs/business_requirements.md).

---

## 7. Technology Stack

- **Language:** Python 3.11+
- **Data Processing:** Polars (primary), PyArrow
- **Data Validation:** Pandera
- **Storage Format:** Apache Parquet
- **Analytical Database:** DuckDB
- **Dashboard:** Streamlit
- **Configuration:** PyYAML
- **Testing & CI:** pytest, GitHub Actions
- **Containerization:** Docker, Docker Compose

---

## 8. System Architecture

The architecture below is **planned** for Phase 1 implementation (not yet built in Week 1):

```text
Client Monthly Files
        |
        v
Python Ingestion
        |
        v
Raw Data Preservation
        |
        v
Structural and Business Validation
        |
        +------> Quarantined Records
        |
        v
Validated Parquet Files
        |
        v
DuckDB Analytical Layer
        |
        +------> Fact Tables
        |
        +------> Dimension Tables
        |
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

See [docs/design_document.md](docs/design_document.md) for the full initial design proposal.

---

## 9. Planned Data Pipeline

1. **Ingestion (`src/civicpulse/ingestion/`):** Read authorized monthly files from `data/raw/` without modifying source files, normalize schema variations once confirmed, and strip direct PII immediately.
2. **Validation (`src/civicpulse/validation/`):** Validate schemas, types, key integrity, and timestamps via Pandera; route invalid records to `data/quarantine/` with reason codes.
3. **Transformation (`src/civicpulse/transformation/`):** Apply business exclusions (`Installation`, `Billing`, `TEST`), map missing areas to `Unallocated`, deduplicate cross-channel tickets within 1 hour, and write validated Parquet datasets to `data/processed/`.
4. **Analytical Layer (`sql/` & `src/civicpulse/analytics/`):** Build DuckDB dimensions, facts (including 7-day repeat detection), and daily aggregates, exposing centralized measures.

---

## 10. Data Validation Strategy

- Declarative schema and domain validation using Pandera.
- Explicit quarantine output with structured reason codes and batch-level reconciliation (`rows read = rows loaded + rows set aside`).
- Zero silent drops: filtered categories (`Installation`, `Billing`, `TEST`) and deduplicated rows are logged in reconciliation counts.
- All unconfirmed data assumptions (such as the October 2026 export format and `AWAITING CUSTOMER` history) are tracked in [docs/decision_log.md](docs/decision_log.md) and [docs/client_questions.md](docs/client_questions.md).

---

## 11. Data Modelling Strategy

- Columnar validated datasets stored as Parquet in `data/processed/`.
- DuckDB analytical model organized into:
  - **Dimension tables** (`sql/dimensions.sql`): Date, Area (including `Unallocated`), Fault Group, and SLA Targets.
  - **Fact table** (`sql/facts.sql`): Ticket-level service fault grain with repeat-complaint linkage, resolution vs. waiting durations, and technician visit counts.
  - **Daily aggregates** (`sql/daily_aggregates.sql`): Pre-aggregated daily metrics by area and fault group for fast dashboard querying.

---

## 12. Analytical Measures

Planned centralized measures (subject to client clarification items D001–D007):
- Qualifying fault ticket volume
- Repeat complaints by area and fault group (7-day inclusive window)
- First-time resolution (FTR) rate by area and month
- Active resolution time separated from customer waiting time
- Technician visits attributable to repeat complaints and estimated visit savings if the five worst-performing areas match the network average

---

## 13. Dashboard Requirements

The planned Streamlit dashboard (`src/civicpulse/dashboard/`) will provide:
- Filters by date range, fault category/group, and operational area
- Trend charts for repeat complaints, FTR, and resolution performance
- Ranked area and fault-group tables
- Technician visit savings analysis
- Full alignment between displayed metrics and verifiable SQL queries

---

## 14. Privacy and Security

- Client datasets are strictly confidential and never committed to Git.
- `.gitignore` excludes `data/raw/*`, `data/processed/*`, `data/quarantine/*`, `reports/*`, `.csv`, `.parquet`, `.duckdb`, `.zip`, `.env`, and credential files (preserving only `.gitkeep` directory markers).
- Customer names, phone numbers, and other direct PII must remain exclusively in `data/raw/` and be excluded from all processed tables, logs, and dashboards.

---

## 15. Repository Structure

```text
CivicPulse/
├── .github/workflows/ci.yml
├── config/settings.yaml
├── data/
│   ├── raw/.gitkeep
│   ├── processed/.gitkeep
│   └── quarantine/.gitkeep
├── docs/
│   ├── business_requirements.md
│   ├── business_rules.md
│   ├── client_questions.md
│   ├── data_dictionary.md
│   ├── decision_log.md
│   └── design_document.md
├── reports/.gitkeep
├── scripts/.gitkeep
├── sql/
│   ├── schema.sql
│   ├── dimensions.sql
│   ├── facts.sql
│   └── daily_aggregates.sql
├── src/civicpulse/
│   ├── __init__.py
│   ├── ingestion/__init__.py
│   ├── validation/__init__.py
│   ├── transformation/__init__.py
│   ├── analytics/__init__.py
│   └── dashboard/__init__.py
├── tests/
│   ├── __init__.py
│   ├── unit/
│   │   ├── __init__.py
│   │   └── test_package_import.py
│   └── integration/__init__.py
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── README.md
└── requirements.txt
```

---

## 16. Installation Instructions

Prerequisites: Python 3.11 or higher.

On Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 17. Development Instructions

- Review open business questions in [docs/client_questions.md](docs/client_questions.md) and [docs/decision_log.md](docs/decision_log.md) before implementing rule-dependent logic.
- Place authorized raw files only in `data/raw/` (never commit them).
- Keep configuration parameters in `config/settings.yaml` and SQL definitions in `sql/`.
- Follow the modular boundaries under `src/civicpulse/` (`ingestion`, `validation`, `transformation`, `analytics`, `dashboard`).
- Docker scaffolding (`Dockerfile`, `docker-compose.yml`) is prepared for future Streamlit execution; dashboard launch commands are documented as pending until the dashboard entrypoint is implemented.

---

## 18. Testing Instructions

Run the test suite with:

```bash
pytest
```

At Week 1 foundation stage, `pytest` runs package import smoke tests (`tests/unit/test_package_import.py`). Unit and integration tests for ingestion, validation, and SQL measures will be added alongside pipeline implementation.

---

## 19. Project Roadmap

- **Week 1 (Current):** Repository setup, project structure, requirements, business rules, client clarification questions, initial technical design, data dictionary template, decision log, Python environment, CI, and Docker scaffolding.
- **Next Phase:** Client clarification resolution, authorized source dataset inspection, data dictionary completion, ingestion and Pandera validation implementation.
- **Subsequent Phases:** Parquet transformation & deduplication, DuckDB dimensional/fact/daily SQL implementation, centralized measures, Streamlit dashboard, acceptance verification, and management findings report.

---

## 20. Current Implementation Status

**Current Stage:** Week 1 Foundation Complete (Documentation, Scaffolding, Environment, CI, and Smoke Tests).

- **Completed:** Project structure, documentation (`docs/`), `.gitignore` security rules, `config/settings.yaml`, SQL scaffolding (`sql/`), Python package layout (`src/civicpulse/`), `requirements.txt`, `pytest.ini`, smoke tests, GitHub Actions CI, and Docker scaffolding.
- **Not Yet Implemented:** Data ingestion pipeline, Pandera validation schemas, Parquet transformations, DuckDB table builds, analytical measures, and Streamlit dashboard.
