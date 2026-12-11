# CivicPulse – Business Rules Specification

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Client:** Tarang Broadband Private Limited
- **Document Status:** Initial Supplied Baseline (Pending Client Confirmation on Open Items)

---

## 1. Purpose

This document records the currently supplied business rules for CivicPulse Phase 1. Rules documented here establish the baseline logic for ingestion, validation, transformation, and metric calculation.

Any edge cases, ambiguities, or dependencies requiring confirmation from Tarang Broadband are explicitly tracked in [decision_log.md](decision_log.md) and [client_questions.md](client_questions.md). Unresolved edge cases must not be silently assumed or hardcoded without documented approval.

---

## 2. Supplied Business Rules

| Rule ID | Domain | Rule Definition | Clarification Dependency |
| :--- | :--- | :--- | :--- |
| **BR-01** | Reporting Period | Analytical reporting covers the 12-month period from **November 2025 to October 2026**. | None (October 2026 schema tracked under D006) |
| **BR-02** | Repeat Complaint Window | A repeat complaint occurs when the **same customer** reports the **same kind of fault** within a **seven-day inclusive window** following a prior qualifying ticket. | Exact anchor timestamp (D001), provisional month-end handling (D004), and area-wide outages (D005) pending |
| **BR-03** | Issue Grouping | Repeat complaints are matched using **same customer ID** and **same issue group** (not necessarily identical raw sub-labels if mapped to a common fault group). | Approved fault-group mapping pending (D002) |
| **BR-04** | Ticket Type Exclusions | **Installation** and **billing** tickets are excluded from service fault analytics. | Exact source values/flags pending dataset inspection |
| **BR-05** | Test Record Exclusion | Records marked or identified as **`TEST`** records must be excluded from analytical outputs. | Exact source markers pending dataset inspection |
| **BR-06** | Missing Area Handling | Records with missing or null operational area values must be represented as **`Unallocated`** rather than dropped silently. | None |
| **BR-07** | Multi-Channel Deduplication | Tickets logged by the same customer through two different channels within **one hour** represent **one single ticket** and must be deduplicated deterministically. | Exact tie-breaking and issue-matching scope pending dataset inspection |
| **BR-08** | Customer Identity & Privacy | Use **customer ID** as the analytical customer identifier. **Do not expose customer names, phone numbers, or other direct PII** outside raw files. | None |
| **BR-09** | Raw Data Immutability | Never modify, overwrite, or delete original source files in `data/raw/`. | None |
| **BR-10** | Row Reconciliation | Every input row read during ingestion must be accounted for (`rows_read = rows_loaded + rows_quarantined`). Excluded records (e.g., billing, installation, `TEST`, deduplicated rows) must be explicitly tracked in reconciliation logs. | Exact reconciliation bucket taxonomy to be finalized during pipeline design |
| **BR-11** | Resolution vs. Waiting Time | **Resolution time** and **customer waiting time** must be tracked and reported separately. | Availability of `AWAITING CUSTOMER` history (D003) and stop-clock status (D001) pending |

---

## 3. Governance Rules for Rule Changes

1. **No Silent Overrides:** If source data inspection or client feedback reveals a conflict with any rule above, the discrepancy must be logged in [decision_log.md](decision_log.md) before modifying code.
2. **No Invented Edge-Case Logic:** Where source columns or historical state logs are missing (for example, `AWAITING CUSTOMER` transition timestamps under D003), the system must not estimate or fabricate durations.
3. **Traceability:** Every implemented transformation rule in `src/civicpulse/` and `sql/` must reference the corresponding Rule ID (`BR-01` through `BR-11`).
