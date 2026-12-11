# CivicPulse – Data Dictionary (Template)

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Client:** Tarang Broadband Private Limited
- **Document Status:** Initial Template – Pending Authorized Dataset Inspection

---

## 1. Usage Instructions

This document defines the standardized metadata structure for all source files and curated analytical fields in CivicPulse.

- **No Fabricated Columns:** Source field names, exact data types, and allowed values must only be populated after inspecting the authorized client monthly exports and SLA targets file.
- **Privacy Classification:** Every field must be assigned a sensitivity classification (`Public`, `Internal`, `Confidential`, or `PII - Restricted`) before entering the transformation layer. Any field classified as `PII - Restricted` (such as customer name or phone number) must not be written outside `data/raw/`.
- **Traceability:** Each field must reference its confirmation status (`PENDING INSPECTION`, `PENDING CLIENT CONFIRMATION`, or `CONFIRMED`).

---

## 2. Source Field Inventory (Pending Dataset Inspection)

| Source file | Source field | Business meaning | Data type | Nullable | Allowed values | Validation rule | Transformation | Sensitivity classification | Confirmation status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_TICKET_ID>` | Unique identifier for a support ticket | `<TBD>` | No | Non-empty unique string/ID | Must be non-null; duplicate-channel rule (`BR-07`) checked | Standardize format/type; retain as grain key | Internal | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_CUSTOMER_ID>` | Analytical customer identifier (`BR-08`) | `<TBD>` | No | Non-empty identifier | Must be non-null for repeat-window linking | Retain as surrogate/analytical customer key | Confidential | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_CUSTOMER_PII_FIELDS>` | Customer name, phone number, or contact details | `<TBD>` | `<TBD>` | N/A | Present in raw only; verify stripped before `data/processed/` | **Drop/exclude** from all processed, Parquet, DuckDB, and report outputs (`BR-08`) | PII - Restricted | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_CREATED_AT>` | Timestamp when ticket was logged | `<TBD>` | No | Valid timestamp within reporting window or audit range | Parseable timestamp; used for `BR-07` and `BR-02` | Normalize timezone/format to UTC or local IST consistently | Internal | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_RESOLUTION_TIMESTAMP>` | Ticket resolution/closure timestamp | `<TBD>` | Yes (if open) | Valid timestamp >= created timestamp | Must not precede created timestamp | Stop-clock choice (`RESOLVED` vs `CLOSED`) depends on `D001` | Internal | PENDING CLIENT CONFIRMATION (`D001`) |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_AREA_NAME>` | Operational service area / team territory | `<TBD>` | Yes | Known operational areas (22 teams) or missing | Missing/blank mapped rather than quarantined (`BR-06`) | Coalesce null/blank values to `Unallocated` (`BR-06`) | Internal | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_ISSUE_TYPE>` | Reported fault or ticket category | `<TBD>` | No | Approved issue types; exclude Installation, Billing, `TEST` (`BR-04`, `BR-05`) | Must map to approved fault taxonomy or quarantine | Map granular issue type to common fault group (`D002`) | Internal | PENDING CLIENT CONFIRMATION (`D002`) |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_CHANNEL>` | Intake channel through which ticket was logged | `<TBD>` | `<TBD>` | `<TBD>` | Used with customer ID and created timestamp for 1-hour deduplication (`BR-07`) | Standardize channel labels | Internal | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_TECH_VISIT_FLAG_OR_COUNT>` | Indicator or count of technician visits for the ticket | `<TBD>` | `<TBD>` | `<TBD>` | Non-negative count or valid boolean | Derive technician visit metrics per ticket and repeat chain | Internal | PENDING INSPECTION |
| `<TBD_MONTHLY_TICKET_EXPORT>` | `<TBD_WAITING_TIME_FIELDS>` | Customer waiting status or `AWAITING CUSTOMER` timestamps | `<TBD>` | `<TBD>` | `<TBD>` | Validate availability before computing waiting duration (`D003`) | Separate waiting duration from resolution duration (`BR-11`) | Internal | PENDING CLIENT CONFIRMATION (`D003`) |
| `<TBD_OCT_2026_EXPORT>` | `<TBD_OCT_SCHEMA_DIFF>` | Fields differing in the October 2026 monthly export | `<TBD>` | `<TBD>` | `<TBD>` | Schema adapter required once confirmed (`D006`) | Align to canonical internal schema | Internal | PENDING CLIENT CONFIRMATION (`D006`) |
| `<TBD_SLA_TARGETS_FILE>` | `<TBD_SLA_MAPPING_FIELDS>` | Issue-type and plan-wise resolution SLA targets | `<TBD>` | No | Positive SLA duration thresholds | Must cover active fault types and customer plans (`D007`) | Join to fact table / measure definitions | Internal | PENDING CLIENT CONFIRMATION (`D007`) |

---

## 3. Quarantine Reason Codes (Planned Taxonomy)

Exact quarantine reason codes will be finalized after inspecting the raw schema and confirming edge cases with the client. Planned categories include:

- `ERR_MISSING_REQUIRED_KEY` (e.g., null ticket ID or customer ID)
- `ERR_INVALID_TIMESTAMP` (e.g., unparseable date or resolution timestamp earlier than creation timestamp)
- `ERR_UNKNOWN_ISSUE_TYPE` (e.g., unmapped issue type outside approved taxonomy)
- `ERR_SCHEMA_MISMATCH` (e.g., missing expected columns or type parse failure)
