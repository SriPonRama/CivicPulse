-- Table: fact_tickets
-- Holds: Validated service fault tickets enriched with resolution duration, SLA target compliance, and 7-day inclusive repeat-complaint linkage.
-- Grain: One row per validated fault ticket_id.

CREATE OR REPLACE TABLE fact_tickets AS
WITH ordered_tickets AS (
    SELECT
        tc.ticket_id,
        tc.created_at,
        tc.closed_at,
        CAST(tc.created_at AS DATE) AS ticket_date,
        tc.ticket_month,
        tc.issue_category,
        tc.area,
        tc.state,
        tc.channel,
        tc.customer_id,
        tc.plan_group,
        CASE
            WHEN tc.closed_at IS NOT NULL
            THEN EPOCH(tc.closed_at - tc.created_at) / 3600.0
            ELSE NULL
        END AS resolution_hours,
        CASE
            WHEN tc.plan_group = 'BUSINESS' THEN dt.business_hrs
            ELSE dt.home_hrs
        END AS sla_target_hours,
        LAG(tc.ticket_id) OVER (
            PARTITION BY tc.customer_id, tc.issue_category
            ORDER BY tc.created_at, tc.ticket_id
        ) AS candidate_prev_ticket_id,
        LAG(tc.created_at) OVER (
            PARTITION BY tc.customer_id, tc.issue_category
            ORDER BY tc.created_at, tc.ticket_id
        ) AS candidate_prev_created_at
    FROM tickets_clean AS tc
    LEFT JOIN dim_targets AS dt
        ON tc.issue_category = dt.issue_category
)
SELECT
    ticket_id,
    created_at,
    closed_at,
    ticket_date,
    ticket_month,
    issue_category,
    area,
    state,
    channel,
    customer_id,
    plan_group,
    resolution_hours,
    sla_target_hours,
    CASE
        WHEN closed_at IS NULL OR sla_target_hours IS NULL THEN NULL
        ELSE resolution_hours <= sla_target_hours
    END AS within_sla,
    CASE
        WHEN candidate_prev_created_at IS NOT NULL
             AND DATE_DIFF('day', CAST(candidate_prev_created_at AS DATE), ticket_date) <= 7
        THEN TRUE
        ELSE FALSE
    END AS is_repeat_7d,
    CASE
        WHEN candidate_prev_created_at IS NOT NULL
             AND DATE_DIFF('day', CAST(candidate_prev_created_at AS DATE), ticket_date) <= 7
        THEN candidate_prev_ticket_id
        ELSE NULL
    END AS prev_ticket_id
FROM ordered_tickets;
