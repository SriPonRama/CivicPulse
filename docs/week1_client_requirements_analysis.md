# CivicPulse -- Week 1 Client Requirements Analysis

-   **Project:** CivicPulse -- Phase 1 (Release 1.0): Data Foundation
    and Service Analytics
-   **Organization:** LogicVeda Technologies (Internship Project)
-   **Client:** Tarang Broadband Private Limited (Kochi, Kerala)
-   **Client Contact:** Anoop Menon, Head of Customer Experience
-   **Mentor:** Chandan Mishra (LogicVeda Technologies)
-   **BRD Reference:** `LV/DEL/BRD/2026-123` (v1.0)
-   **Document Status:** Week 1 Deliverable -- Client Clarifications
    Recorded (Both Client & Mentor Sign-Offs **Pending / NOT Approved**)

------------------------------------------------------------------------

## 1. Project and Client Context

Tarang Broadband Private Limited provides broadband internet services
across **Kochi**, **Thrissur**, and **Alappuzha**, serving approximately
**92,000 customer connections** through **22 operational area teams**.

Management believes that support tickets are frequently closed without
resolving the underlying technical faults, causing customers to submit
repeat complaints within days and generating avoidable technician
visits. Existing reporting does not reliably link repeat tickets to
their underlying faults or separate customer-induced waiting delays from
active resolution time.

### Central Business Question

> "Which areas and fault types generate the most repeat complaints, and
> how many technician visits could be saved if the five worst-performing
> areas reached the average?"

The Phase 1 analytics platform is scoped to ingest 12 monthly ticket
exports covering **November 2025 through October 2026**, enforce strict
data validation and privacy controls, build a reproducible DuckDB
analytical layer over Parquet, and deliver a centralized Streamlit
dashboard and concise management report.

------------------------------------------------------------------------

## 2. Week 1 Requirements Review

During Week 1, the initial Business Requirements Document
([business_requirements.md](business_requirements.md)), supplied
business rules ([business_rules.md](business_rules.md)), formal
clarification questions ([client_questions.md](client_questions.md)),
and initial decision log ([decision_log.md](decision_log.md)) were
reviewed against operational edge cases before finalizing data models or
KPI definitions.

> **Baseline Preservation Note:** The existing
> [client_questions.md](client_questions.md)
> (`Status: Draft – Awaiting submission to client`) and
> [decision_log.md](decision_log.md) (`D001`--`D007` marked
> `PENDING CLIENT CONFIRMATION`) represent the **pre-clarification Week
> 1 baseline** and have been left unmodified in the repository.

### Baseline Functional & Governance Requirements Reviewed

-   **Monthly Ingestion & Reproducibility:** Load 12 monthly files
    independently, in any order, and idempotently (repeating a monthly
    load must not change downstream counts or metrics), with a
    single-command rebuild from raw files.
-   **Data Integrity & Quarantine:** Account for every input row
    (`rows read = rows loaded + rows set aside`), preserve unmodified
    raw files, and quarantine invalid or out-of-scope rows with explicit
    reason codes.
-   **Standardization & Privacy:** Represent missing area values as
    `Unallocated`, deduplicate multi-channel tickets logged within one
    hour (`BR-07`), and strip direct PII (customer names and phone
    numbers) before data leaves the raw layer.
-   **Analytical & Reporting Expectations:** Deliver DuckDB fact,
    dimension, and daily aggregate tables; centralized SQL-reproducible
    measures; dashboard filters (date, category, area) with trends and
    ranked tables; and a management report with at most six charts and
    three recommendations.

### Ambiguities Identified Requiring Client Input

Review of the baseline documentation surfaced critical ambiguities in
timestamp definitions (`RESOLVED` vs. `CLOSED` with 48-hour
auto-closure), fault grouping for repeat complaints, `AWAITING CUSTOMER`
waiting-time tracking, FTR window maturity, area-wide outage
attribution, October 2026 export schema consistency, SLA target
structure, customer ID uniqueness, and technician visit tracking.

------------------------------------------------------------------------

## 3. Questions Raised to the Client

### 3.1 Formal Clarification Questions (`docs/client_questions.md`)

The seven formal questions prepared for **Anoop Menon** (Head of
Customer Experience) in [client_questions.md](client_questions.md) are:

1.  **Resolution Time Calculation (Question 1 / D001):** Should the
    resolution clock stop when a ticket reaches `RESOLVED`, or only when
    it reaches `CLOSED`, given 48-hour automatic closure after customer
    silence?
2.  **Issue Grouping for Repeat Complaints (Question 2 / D002):** Could
    you provide or confirm the approved mapping of individual issue
    types into common fault groups (e.g., whether `NO INTERNET` and
    `LINK DOWN` map to the same underlying fault)?
3.  **Customer Waiting Time (Question 3 / D003):** Does the source
    system maintain historical enter/exit timestamps for
    `AWAITING CUSTOMER` in the monthly exports or an authorized
    auxiliary source, so waiting durations do not have to be estimated?
4.  **First-Time Resolution Reporting (Question 4 / D004):** Should
    monthly FTR figures remain provisional until the complete seven-day
    repeat window has elapsed?
5.  **Area-Wide Outages (Question 5 / D005):** When multiple customers
    report the same area-wide network outage, should those complaints
    count against the area teams as repeat complaints, or is there an
    outage/incident reference?
6.  **October 2026 Export (Question 6 / D006):** What changed in the
    October 2026 export format or ticket system, and is there a revised
    data dictionary or updated field mapping?
7.  **SLA Mapping (Question 7 / D007):** Does the supplied targets file
    contain the complete issue-type and plan-wise resolution SLA
    mapping, and do any additional SLA exceptions or rules apply?

### 3.2 Additional Follow-Up Scope Topics Raised

Alongside the seven formal questions above, the following operational
and data-quality topics were raised during Week 1 client discussions:

-   **Dataset Access & Customer Identity:** Where the 12 monthly exports
    and report formats are located, whether customer IDs are
    consistently formatted, and whether customer IDs remain unique
    across cancellations/reconnections.
-   **FTR Impact of Reopening & Technician Visits:** Whether ticket
    reopening or technician visits alter FTR status.
-   **Technician Visit Counts:** Whether technician visit counts are
    required and recorded in the source files.
-   **Scope Exclusions:** Formal confirmation of installation and
    billing ticket exclusions.

------------------------------------------------------------------------

## 4. Client Responses and Confirmed Business Rules

The following responses were provided by **Anoop Menon** (Head of
Customer Experience, Tarang Broadband) during Week 1 clarification
discussions. Exact business meanings are preserved below, alongside
remaining open dependencies attributed to the respective stakeholders.

### 4.1 Dataset Availability and Customer Identity

-   **Source Availability:** Twelve monthly files and report formats are
    available in the project Documents card.
-   **Customer ID Format Consistency:** Customer IDs are consistently
    formatted.
-   **Customer ID Reuse (Data-Quality Risk):** An ID may be reused when
    a connection is cancelled and a new customer takes the same line.
    This affects approximately **2% of customers annually**. Because ID
    reuse can link two different subscribers under the same customer ID,
    repeat-customer identification is **not** completely solved by
    `CUST_ID` alone and remains a documented data-quality risk.

### 4.2 Fault Grouping and Seven-Day Repeat Rule

-   **Confirmed Fault-Group Mappings (Newer / Post-February Names):**
    -   **Group 1:** `NO INTERNET`, `LINK DOWN`, `ONT FAULT`,
        `FREQUENT DISCONNECTION`
    -   **Group 2:** `SLOW SPEED`, `WIFI ISSUE`
-   **Repeat Complaint Definition:** A ticket is classified as a repeat
    complaint if the **same customer** reports the **same fault group**
    within **seven days** of an earlier ticket.
-   **Counting Rule:** **Each later qualifying complaint** counts as a
    repeat.
-   **Legacy Pre-February Fault Names (Pending):** Old fault names used
    before February require a mapping from **Ms. Nair**. This mapping is
    **pending**.

### 4.3 First-Time Resolution (FTR) Definition and Reporting Rule

-   **Definition:** FTR uses the **same seven-day repeat definition** (a
    qualifying fault ticket without a subsequent same-customer,
    same-fault-group repeat complaint within seven days).
-   **Non-Impacting Factors:** Ticket **reopening** and **technician
    visits** do **not** affect FTR.
-   **Provisional vs. Final Reporting Rule:** Monthly FTR must be
    reported as final **only after the 7th of the following month**
    (once the full seven-day observation window has closed for month-end
    tickets). Any figures reported earlier **must be marked
    provisional**.

### 4.4 Resolution Time and Customer Waiting Time Limitations

-   **Missing Waiting-Time History:** Customer waiting time is **not
    recorded** in the supplied files.
-   **Single Closing Timestamp:** The exports contain **one closing
    timestamp** and **no separate assignment or resolution timestamps**.
-   **Auto-Closure Behaviour:** Approximately **60% of tickets**
    experience automatic closure **48 hours after resolution**.
-   **Handling `AWAITING CUSTOMER` Tickets (Release 1.0):** Report
    `AWAITING CUSTOMER` tickets **separately** and explicitly state that
    **waiting time is unknown**. Anoop Menon confirmed that **Mr. Kurian
    accepts this for Release 1.0**.
-   **Confirmed Business Rule (`CREATED` to `RESOLVED`):** Resolution
    time must run from **`CREATED` to `RESOLVED`**.
-   **Actual `RESOLVED` Timestamp Source / Closing Rule (Pending):**
    Because exports only include a single closing timestamp and ~60%
    auto-close 48 hours after resolution, the actual `RESOLVED`
    timestamp source and the system's closing timestamp rule are **not
    yet confirmed** and must still be confirmed by **Ms. Pillai**.

### 4.5 Technician Visits and SLA Targets

-   **Technician Visits:** Technician visit count is **required** for
    analytics; however, **Joseph Kurian** must still confirm whether
    visit counts are recorded in the source files (**pending**).
-   **Confirmed SLA Targets:**
    -   **Home Plan SLA:** **24 hours**
    -   **Business Plan SLA:** **4 hours**
-   **SLA Uniformity:** SLA targets **do not vary** by fault category or
    service area.

### 4.6 Scope Exclusions and Area-Wide Outage Requirements

-   **Installation & Billing Exclusions (Pending):** Exclusion of
    installation and billing tickets is still awaiting **Anoop Menon's
    confirmation**.
-   **Area-Team Attribution:** Area-wide outages **must not count
    against the area team**.
-   **NOC Outage Log Dependency (Pending):** **NOC** will provide an
    outage log containing **area**, **start time**, and **end time**.
    This NOC log has **not yet been supplied**.
-   **Data Retention:** Outage tickets **must be kept** in the
    analytical dataset (not deleted during ingestion).
-   **Dual Reporting Views:** Every analytical measure must be presented
    in **two views**:
    1.  **Including outage tickets**
    2.  **Excluding outage tickets**
-   **Ticket-to-Outage Matching (Pending):** The exact ticket-to-outage
    matching rule is **not yet confirmed**.

### 4.7 October 2026 Export

-   **Status:** **No response** has yet been provided regarding the
    October 2026 export differences. Marked **PENDING CLIENT
    CONFIRMATION**.

------------------------------------------------------------------------

## 5. Technical Implications and Existing Implementation Gaps

### 5.1 Technical Implications of Client Responses

1.  **Customer ID Reuse (~2% Annual Churn) Data-Quality Risk:**
    -   Reassigning a cancelled line's `CUST_ID` to a new subscriber
        (~2% annually) means `CUST_ID` does not strictly guarantee
        single-person identity across the 12-month horizon.
    -   If a connection is reassigned within a 7-day window, a new
        customer's fault could create a false-positive repeat complaint
        or distort FTR and subscriber-level counts. This limitation must
        be surfaced explicitly in analytical documentation and
        management findings.
2.  **Two-Group Fault Hierarchy & Legacy Mapping Dependency:**
    -   Repeat-complaint matching must group tickets using the two
        confirmed fault groups (`Group 1`: `NO INTERNET`, `LINK DOWN`,
        `ONT FAULT`, `FREQUENT DISCONNECTION`; `Group 2`: `SLOW SPEED`,
        `WIFI ISSUE`), while retaining granular category visibility for
        reporting.
    -   Pre-February tickets cannot be safely classified until Ms. Nair
        provides the legacy fault-name mapping.
3.  **Resolution Duration vs. Single Closing Timestamp (`48-Hour`
    Auto-Closure):**
    -   While the business rule is `CREATED` to `RESOLVED`, exports
        contain only a single closing timestamp, no separate
        assignment/resolution timestamps, and ~60% auto-closure 48
        hours after resolution.
    -   Computing resolution duration directly from the single closing
        timestamp risks inflating resolution durations by 48 hours on
        auto-closed tickets and distorting 24-hour / 4-hour SLA
        compliance until Ms. Pillai confirms the closing timestamp rule
        and the actual `RESOLVED` timestamp source/derivation.
4.  **Waiting Time & `AWAITING CUSTOMER` Segmentation:**
    -   Per Release 1.0 acceptance (confirmed via Anoop Menon and
        Mr. Kurian), waiting time must **not** be estimated or
        fabricated. `AWAITING CUSTOMER` tickets must be reported
        separately with waiting time explicitly labelled as `Unknown`.
5.  **FTR Maturity Gating (`7th of Following Month`):**
    -   Monthly FTR reporting must check whether the reporting cut-off
        is past the 7th day of the following month; any earlier monthly
        figures must carry a `Provisional` marker, and reopening or
        technician visits must not alter FTR eligibility.
6.  **Uniform Plan-Level SLA Lookup & Format Inspection:**
    -   Uniform SLAs (`Home: 24 hours`, `Business: 4 hours`) simplify
        SLA evaluation to plan tier (`HOME` vs. `BUSINESS`), while
        inspection of the actual 12 monthly files and report formats in
        the Documents card is still needed to verify raw schemas and
        `UNKNOWN` plan values.
7.  **Dual-View Outage Reporting Architecture:**
    -   Retaining outage tickets and presenting all measures in two
        views (*including* vs. *excluding* outage tickets) requires an
        outage-attribution flag in the analytical layer, which remains
        blocked until the NOC outage log (`area`, `start time`,
        `end time`) and exact ticket-to-outage matching rule are
        supplied.
8.  **Technician Visit Metric Readiness:**
    -   Answering the repeat-visit savings question depends on Joseph
        Kurian confirming whether visit counts exist in the source
        files.

### 5.2 Alignment Gaps with Existing Repository Code and Documentation

*(Observation only: the gaps below exist in current repository artifacts
and have **not** yet been fixed or modified as part of this Week 1
documentation task.)*

| Existing Repository Artifact | Current Implementation / State | Gap vs. Clarified Client Requirements |
| :--- | :--- | :--- |
| [src/civicpulse/validation/rules.py](../src/civicpulse/validation/rules.py) | `ISSUE_CANONICAL_MAP` maps newer fault names into 6 individual categories; `EXCLUDED_ISSUE_REASONS` already quarantines `INSTALLATION` and `BILLING`; `_check_row_reason` only checks `DUPLICATE_IN_FILE` (same `TICKET_ID`), not 1-hour cross-channel deduplication (`BR-07`). | Does not yet implement the 2-group fault mapping (`Group 1` vs. `Group 2`) or pre-Feb legacy labels (pending Ms. Nair), and provisionally enforces installation/billing exclusion ahead of Anoop Menon's confirmation. |
| [sql/fact_tickets.sql](../sql/fact_tickets.sql) | Computes `resolution_hours` as `(closed_at - created_at) / 3600.0`; partitions 7-day `is_repeat_7d` by `(customer_id, issue_category)` (6 categories); lacks FTR provisional gating, `AWAITING CUSTOMER` waiting-time separation, and dual-view outage flags. | Diverges from confirmed 2-group repeat matching, `CREATED` to `RESOLVED` rule (pending Ms. Pillai's closing timestamp rule), post-7th provisional FTR rule, and dual outage reporting views. |
| [sql/dim_targets.sql](../sql/dim_targets.sql) | Reads per-`ISSUE` `HOME_HRS` and `BUSINESS_HRS` from `data/raw/TB_tickets_targets.csv`. | Structured by `issue_category`, whereas Anoop Menon confirmed uniform plan-level SLAs (`Home: 24h`, `Business: 4h`) that do not vary by fault category or area. |
| [docs/design.md](design.md) | Documents 6-category repeat logic on `fact_tickets`, `closed_at - created_at` resolution hours, per-category `dim_targets`, and Day 7 approval status `Pending Review` for Chandan Mishra and Anoop Menon. | Requires eventual alignment once pending confirmations (Ms. Nair, Ms. Pillai, Joseph Kurian, Anoop Menon, NOC) are resolved and approved; neither technical design nor requirements have sign-off yet. |

------------------------------------------------------------------------

## 6. Pending Confirmations and External Data Dependencies

| ID / Ref | Pending Item | Responsible Stakeholder / Source | Dependency Type | Impact if Unresolved |
| :--- | :--- | :--- | :--- | :--- |
| **DEP-01** | Pre-February historical fault-name mapping | **Ms. Nair** | Client Mapping | Pre-Feb rows with legacy fault labels cannot be mapped into Group 1 / Group 2 and risk quarantine as unknown categories. |
| **DEP-02** | System closing timestamp rule & actual `RESOLVED` timestamp source/behaviour | **Ms. Pillai** | Client Clarification (D001) | Prevents accurate `CREATED` to `RESOLVED` duration and SLA breach evaluation on ~60% auto-closed tickets. |
| **DEP-03** | Confirmation of whether technician visit counts are recorded in monthly files | **Joseph Kurian** | Client Confirmation | Blocks calculation of repeat-attributable technician visits and 5-worst-area visit savings. |
| **DEP-04** | Confirmation of installation and billing ticket exclusions | **Anoop Menon** | Client Confirmation | Scope boundary for fault analytics (`OUT_OF_SCOPE_INSTALLATION` / `OUT_OF_SCOPE_BILLING`) remains unratified. |
| **DEP-05** | Delivery of NOC outage log (`area`, `start time`, `end time`) | **NOC (Tarang Broadband)** | External Dataset | Cannot identify area-wide outage tickets or compute the "excluding outage tickets" view. |
| **DEP-06** | Exact ticket-to-outage matching rule | **Client / NOC** | Client Clarification (D005) | Cannot implement deterministic join logic between fault tickets and NOC outage windows. |
| **DEP-07** | Clarification of October 2026 export format/schema changes | **Anoop Menon / Client** | Client Clarification (D006) | Blocks schema inspection and ingestion validation for October 2026 data. |
| **DEP-08** | Access/inspection of the 12 monthly files and report formats from the Documents card | **Project Documents Card** | External Dataset | Actual schema verification and production pipeline runs cannot proceed without supplied files. |

------------------------------------------------------------------------

## 7. Requirement Status Summary

> **Governance Note:** Neither **Anoop Menon** (Client Contact) nor
> **Chandan Mishra** (LogicVeda Mentor) has approved the technical
> design or signed off on final requirements. Items marked
> `PARTIALLY CONFIRMED` or `PENDING CLIENT CONFIRMATION`---as well as
> active data-quality risks---must not be treated as finalized
> approvals.

| Requirement Area | Status | Summary of Current State |
| :--- | :--- | :--- |
| Customer ID format consistency | **CONFIRMED** | Customer IDs are consistently formatted across exports. |
| Unique customer identity (ID reuse on churn) | **PARTIALLY CONFIRMED** *(Data-Quality Risk)* | `CUST_ID` is reused on cancelled lines taken by new customers (`~2%` annually). Repeat-customer identification is **not** fully solved and carries false-repeat / subscriber-conflation risk. |
| Fault-group taxonomy | **PARTIALLY CONFIRMED** | Post-Feb names confirmed (`Group 1`: `NO INTERNET`, `LINK DOWN`, `ONT FAULT`, `FREQUENT DISCONNECTION`; `Group 2`: `SLOW SPEED`, `WIFI ISSUE`); pre-Feb fault mapping pending from **Ms. Nair**. |
| Seven-day repeat complaint rule | **CONFIRMED** *(Execution partially dependent on Ms. Nair)* | Same customer reporting same fault group within 7 days; each later qualifying complaint counts as a repeat (full pre-Feb execution depends on `DEP-01`). |
| FTR definition & provisional rule | **CONFIRMED** | Uses 7-day repeat rule; reopening and technician visits do not affect FTR; final after the 7th of the following month, earlier values marked provisional. |
| Waiting time & `AWAITING CUSTOMER` handling (Release 1.0) | **CONFIRMED** | Waiting time is absent from exports; `AWAITING CUSTOMER` tickets reported separately with waiting time stated as unknown (accepted by **Mr. Kurian** for Release 1.0). |
| Resolution-time rule & timestamp source | **PARTIALLY CONFIRMED** | Business rule (`CREATED` to `RESOLVED`) is confirmed, but exports have only one closing timestamp (~60% auto-close after 48h) and the actual `RESOLVED` timestamp source / closing rule remains **PENDING** from **Ms. Pillai**. |
| SLA targets (`Home: 24h`, `Business: 4h`, uniform) | **CONFIRMED** | Home = 24 hours, Business = 4 hours; uniform across all fault categories and service areas. |
| Technician visit counts | **PARTIALLY CONFIRMED** | Metric is required; whether visit counts exist in the files is **PENDING** confirmation from **Joseph Kurian**. |
| Installation & billing ticket exclusions | **PENDING CLIENT CONFIRMATION** | Baseline exclusion exists in BRD/rules, awaiting **Anoop Menon's** confirmation. |
| Area-wide outage reporting views | **PARTIALLY CONFIRMED** | Keep outage tickets, exclude from area-team blame, and show two views (including/excluding outages); NOC log (`area`, `start`, `end`) and exact matching rule are **PENDING**. |
| October 2026 export format | **PENDING CLIENT CONFIRMATION** | No client response received yet. |
| Technical design & formal sign-off (Client & Mentor) | **PENDING CLIENT CONFIRMATION** | Neither **Anoop Menon** (client) nor **Chandan Mishra** (mentor) has approved the technical design or signed off on final requirements. |
