# CivicPulse – Measure Definitions Agreement & Review Figures

- **Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics
- **Client Contact:** Anoop Menon, Head of Customer Experience (Tarang Broadband Private Limited)
- **Centralized Implementation:** [src/civicpulse/analytics/measures.py](../src/civicpulse/analytics/measures.py)
- **Reproducing Verification Script:** [scripts/verify_review_figures.py](../scripts/verify_review_figures.py)

---

## 1. Agreed Measure Definitions & Open Dependencies

| Measure | Agreed Definition (Release 1.0) | Source / Limitation & Status |
| :--- | :--- | :--- |
| **Ticket Volume** | Count of deduplicated qualifying fault tickets (`ticket_id` unique) excluding `TEST` rows (`BR-05`), and provisionally excluding `INSTALLATION` and `BILLING` (`BR-04`). | `TEST` exclusion **Confirmed**; `INSTALLATION`/`BILLING` provisional exclusion **Pending Anoop Menon confirmation**. |
| **Median & P90 Time to Close** | Elapsed hours from `created_at` to `closed_at` across closed tickets (`closed_at IS NOT NULL AND closed_at >= created_at AND state NOT IN ('OPEN', 'AWAITING CUSTOMER')`), using DuckDB `MEDIAN` and `QUANTILE_CONT(..., 0.90)`. | **Provisional (`CREATED` to `CLOSED`):** Confirmed rule is `CREATED` to `RESOLVED`, but exports expose a single closing timestamp with ~60% auto-closing 48h after resolution (**Pending Ms. Pillai**). Waiting time is **absent** and not estimated; `AWAITING CUSTOMER` tickets are reported separately. |
| **Open Backlog** | Count of qualifying tickets with `closed_at IS NULL` and confirmed open state (`OPEN`, `AWAITING CUSTOMER`) as of the reporting cutoff. | **Confirmed** (`missing_state_unclosed_count` tracked separately rather than auto-classified as open). |
| **Share Closed Within Allowed Time (SLA %)** | Percentage of known-plan closed tickets meeting uniform SLA targets (`HOME`: **24 hours**, `BUSINESS`: **4 hours**). `UNKNOWN`-plan closed tickets are excluded from the SLA denominator and reported separately. | **Confirmed** uniform plan-level SLA targets (`24h` / `4h`) per Anoop Menon. |
| **7-Day Repeat Complaints** | Qualifying ticket where the same `customer_id` raises another complaint in the same fault group within **7 days inclusive**. | Post-Feb fault names confirmed; pre-Feb legacy mapping (**Ms. Nair**) and NOC outage dual views (**NOC log**) remain **Pending**. `CUST_ID` ~2% annual reuse risk documented. |

---

## 2. Three Key Review Figures & Reproducing SQL Queries

All figures below were reproduced directly against `data/processed/civicpulse.duckdb` (`fact_tickets`, 12 monthly files `2025-11` to `2026-10`) and cross-checked 1:1 against `compute_service_measures()` via `scripts/verify_review_figures.py`.

### Review Figure 1: Qualifying Fault Ticket Volume (`29,608`) & Open Backlog (`2,941`)

```sql
SELECT
    COUNT(*)::BIGINT AS ticket_volume,
    COUNT(*) FILTER (
        WHERE closed_at IS NULL
          AND state IN ('OPEN', 'AWAITING CUSTOMER')
    )::BIGINT AS open_backlog,
    COUNT(*) FILTER (
        WHERE state = 'AWAITING CUSTOMER'
    )::BIGINT AS awaiting_customer_count
FROM fact_tickets;
```

- **Recorded Output:** `ticket_volume = 29,608`, `open_backlog = 2,941`, `awaiting_customer_count = 1,446`

### Review Figure 2: Provisional Time to Close — Median (`11.50 hrs`) & 90th Percentile (`58.50 hrs`)

```sql
SELECT
    COUNT(*)::BIGINT AS closed_ticket_count,
    ROUND(MEDIAN(EPOCH(closed_at - created_at) / 3600.0), 2) AS median_time_to_close_hours,
    ROUND(QUANTILE_CONT(EPOCH(closed_at - created_at) / 3600.0, 0.90), 2) AS p90_time_to_close_hours
FROM fact_tickets
WHERE closed_at IS NOT NULL
  AND closed_at >= created_at
  AND state NOT IN ('OPEN', 'AWAITING CUSTOMER');
```

- **Recorded Output:** `closed_ticket_count = 26,667`, `median_time_to_close_hours = 11.50`, `p90_time_to_close_hours = 58.50`

### Review Figure 3: Share Closed Within Allowed SLA Time (`67.83%`)

```sql
WITH sla_eval AS (
    SELECT
        EPOCH(closed_at - created_at) / 3600.0 AS elapsed_hours,
        CASE
            WHEN plan_group = 'HOME' THEN 24.0
            WHEN plan_group = 'BUSINESS' THEN 4.0
            ELSE NULL
        END AS sla_target_hours
    FROM fact_tickets
    WHERE closed_at IS NOT NULL
      AND closed_at >= created_at
      AND state NOT IN ('OPEN', 'AWAITING CUSTOMER')
)
SELECT
    COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL AND elapsed_hours <= sla_target_hours)::BIGINT AS sla_met_count,
    COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL)::BIGINT AS sla_eligible_closed_count,
    COUNT(*) FILTER (WHERE sla_target_hours IS NULL)::BIGINT AS unknown_plan_closed_count,
    ROUND(
        COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL AND elapsed_hours <= sla_target_hours) * 100.0
        / NULLIF(COUNT(*) FILTER (WHERE sla_target_hours IS NOT NULL), 0),
        2
    ) AS share_closed_within_sla_pct
FROM sla_eval;
```

- **Recorded Output:** `sla_met_count = 17,015`, `sla_eligible_closed_count = 25,085`, `unknown_plan_closed_count = 1,582`, `share_closed_within_sla_pct = 67.83%`

---

## 3. Supporting Reconciliation Check (Quarantine / Rejects Table)

No failing or out-of-scope row is dropped or silently corrected (`rows_read = 34,760` = `29,608` clean + `5,152` quarantined in `tickets_quarantine`):

```sql
SELECT reason_code, COUNT(*)::BIGINT AS row_count
FROM tickets_quarantine
GROUP BY reason_code
ORDER BY row_count DESC;
```

- `OUT_OF_SCOPE_INSTALLATION`: `1,817`
- `OUT_OF_SCOPE_BILLING`: `1,761`
- `DUPLICATE_IN_FILE`: `675`
- `MISSING_CUSTOMER_ID`: `496`
- `CLOSED_BEFORE_CREATED`: `322`
- `NON_TICKET_TEST_ROW`: `81`
