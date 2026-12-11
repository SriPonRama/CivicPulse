# CivicPulse – Business Requirements Document (Phase 1)

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Organization:** LogicVeda Technologies (Internship Project)
- **Client:** Tarang Broadband Private Limited
- **Client Contact:** Anoop Menon, Head of Customer Experience
- **Document Status:** Initial Baseline – Subject to Client Clarification

---

## 1. Client Information

- **Client Name:** Tarang Broadband Private Limited
- **Industry:** Broadband Internet Service Provider
- **Headquarters:** Kochi, Kerala
- **Service Regions:** Kochi, Thrissur, and Alappuzha
- **Operational Scale:** Approximately 92,000 customer connections supported by 22 area teams
- **Primary Stakeholder:** Anoop Menon, Head of Customer Experience

---

## 2. Business Problem

Tarang Broadband suspects that customer support tickets are being closed without resolving the underlying technical faults. As a result, customers repeatedly report the same issue within a few days of ticket closure, driving avoidable repeat complaints and unnecessary technician dispatches.

Existing operational reporting does not adequately link repeat tickets back to their original underlying faults, making it difficult for management to quantify first-time resolution effectiveness or isolate the areas and fault categories causing repeat service demand.

### Central Business Question

> "Which areas and fault types generate the most repeat complaints, and how many technician visits could be saved if the five worst-performing areas reached the average?"

---

## 3. Client Expectations (Analytical Outputs)

The Phase 1 analytics platform is expected to answer the central business question and deliver reliable reporting on:

1. Repeat complaints broken down by operational area.
2. Repeat complaints broken down by fault type.
3. First-time resolution performance by area and month.
4. Customer waiting time separated from active resolution time.
5. Technician visits attributable to repeat complaints (including potential visit savings if the five worst-performing areas match the network average).

---

## 4. Common Functional Requirements

Based on the supplied project brief, the system must satisfy the following functional requirements:

1. **Independent Monthly Ingestion:** Twelve monthly source files (covering November 2025 to October 2026) must load independently.
2. **Order Independence:** Monthly files may be loaded in any order without affecting final analytical results.
3. **Idempotency:** Loading the same monthly file more than once must not duplicate records or change metrics.
4. **Complete Row Reconciliation:** Every input row must be accounted for (`rows read = rows loaded + rows set aside`).
5. **Quarantine with Reason Codes:** Invalid or non-conforming rows must be quarantined with explicit reason codes.
6. **Raw Data Immutability:** Original raw source files must remain unmodified.
7. **Dimensional Data Model:** Fact and dimension tables must be built to support analytical querying.
8. **Daily Analytical Layer:** A daily aggregated analytical table must be generated.
9. **Centralized Measure Definitions:** Business metrics and KPIs must be defined in one central layer rather than duplicated across views.
10. **Interactive Dashboard Filtering:** The dashboard must support filtering by date, fault category, and operational area.
11. **Dashboard Visualizations:** The dashboard must include time-series trends and ranked performance tables.
12. **Management Report Constraints:** The management findings report must contain at most six charts and three actionable recommendations.
13. **SQL Reproducibility:** Every key dashboard measure must be reproducible directly through SQL queries against the analytical layer.

---

## 5. Acceptance Criteria

Phase 1 deliverables must pass the following acceptance checks:

| Criterion | Verification Expectation | Status |
| :--- | :--- | :--- |
| Row reconciliation | `Rows read = rows loaded + rows set aside` holds for every ingestion run | Planned |
| Load idempotency | Loading a monthly dataset twice produces zero change in downstream tables and metrics | Planned |
| SQL auditability | At least three key dashboard figures are independently reproducible via SQL queries | Planned |
| Privacy compliance | No customer personally identifiable information (names, phone numbers) appears outside raw files | Planned |
| Single-command rebuild | The full analytical pipeline can be rebuilt cleanly from raw files with one command | Planned |
| Client-specific acceptance points | Specific operational edge cases and metric rules confirmed by the client pass verification | Pending client clarification |
| Live walkthrough | End-to-end solution walkthrough passes live review | Planned |
| Individual ownership | Developer/team member can explain, present, and modify their implemented components | Planned |

---

## 6. Known Requirements vs. Items Pending Clarification

### Known Baseline Requirements

- Reporting horizon spans November 2025 through October 2026 (12 monthly exports).
- Core exclusions: installation tickets, billing tickets, and `TEST` records.
- Missing operational area values are standardized as `Unallocated`.
- Analytical customer identity relies solely on customer ID (no names or phone numbers exposed).
- Repeat complaint detection uses a 7-day inclusive window for the same customer and issue group, and cross-channel tickets within one hour are treated as one ticket.

### Items Requiring Client Clarification

The following items are **not yet finalized** and remain pending formal response from Anoop Menon (see [client_questions.md](client_questions.md) and [decision_log.md](decision_log.md)):

1. **D001 – Resolution Timestamp:** Whether resolution time stops at `RESOLVED` or `CLOSED` (considering 48-hour auto-closure).
2. **D002 – Issue Group Mapping:** Approved mapping of granular issue types into common fault groups for repeat complaint matching.
3. **D003 – Customer Waiting Time:** Availability of `AWAITING CUSTOMER` state-transition timestamps in source exports or an auxiliary source.
4. **D004 – First-Time Resolution Window:** Whether monthly first-time resolution figures should be flagged as provisional until the 7-day repeat window completes.
5. **D005 – Area-Wide Outages:** Whether shared area-wide network outage complaints count as area repeat complaints or are excluded/referenced via an outage ID.
6. **D006 – October 2026 Export Format:** Clarification of structural/schema differences in the October 2026 monthly export.
7. **D007 – SLA Mapping:** Confirmation of completeness of the issue-type and plan-wise SLA targets file and any exceptions.
