# CivicPulse – Decision Log

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Client:** Tarang Broadband Private Limited
- **Client Contact:** Anoop Menon (Head of Customer Experience)

All unresolved business and schema questions are recorded below. No item may be treated as an approved design decision until formal client confirmation is received and recorded.

| Decision ID | Topic | Current understanding | Status | Client confirmation | Date |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D001** | Resolution timestamp | Unconfirmed whether the resolution clock stops at `RESOLVED` or `CLOSED` (tickets may auto-close after 48 hours of customer silence). | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D002** | Issue group mapping | Repeat complaints require grouping by common fault type (e.g., whether `NO INTERNET` and `LINK DOWN` map to the same group), awaiting approved mapping table. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D003** | Customer waiting time | Unconfirmed whether monthly exports or an authorized auxiliary source contain enter/exit timestamps for `AWAITING CUSTOMER` state transitions; durations will not be estimated. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D004** | First-time resolution calculation | Unconfirmed whether monthly first-time resolution figures should remain provisional until the full 7-day inclusive repeat observation window has elapsed. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D005** | Area-wide outage treatment | Unconfirmed whether shared area-wide network outage complaints count as repeat complaints against area teams or are separated via an outage/incident reference. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D006** | October export format | The October 2026 export appears to differ from the other monthly files; awaiting clarification on format changes, ticket system updates, or revised field mappings. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
| **D007** | SLA mapping | Unconfirmed whether the supplied targets file covers the complete issue-type and plan-wise resolution SLA mapping or if additional SLA exceptions apply. | PENDING CLIENT CONFIRMATION | Pending | 2026-12-11 |
