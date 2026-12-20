-- Table: daily_ticket_summary
-- Holds: Daily opened tickets, closed tickets, and end-of-day open backlog by fault category and service area.
-- Grain: One row per active (summary_date, issue_category, area).

CREATE OR REPLACE TABLE daily_ticket_summary AS
WITH opened AS (
    SELECT
        ticket_date AS summary_date,
        issue_category,
        area,
        COUNT(*) AS tickets_opened
    FROM fact_tickets
    GROUP BY ticket_date, issue_category, area
),
closed AS (
    SELECT
        CAST(closed_at AS DATE) AS summary_date,
        issue_category,
        area,
        COUNT(*) AS tickets_closed
    FROM fact_tickets
    WHERE closed_at IS NOT NULL
    GROUP BY CAST(closed_at AS DATE), issue_category, area
),
category_areas AS (
    SELECT DISTINCT
        issue_category,
        area
    FROM fact_tickets
),
calendar_grid AS (
    SELECT
        dc.calendar_date AS summary_date,
        ca.issue_category,
        ca.area
    FROM dim_calendar AS dc
    CROSS JOIN category_areas AS ca
),
daily_joined AS (
    SELECT
        cg.summary_date,
        cg.issue_category,
        cg.area,
        CAST(COALESCE(o.tickets_opened, 0) AS INTEGER) AS tickets_opened,
        CAST(COALESCE(c.tickets_closed, 0) AS INTEGER) AS tickets_closed
    FROM calendar_grid AS cg
    LEFT JOIN opened AS o
        ON cg.summary_date = o.summary_date
        AND cg.issue_category = o.issue_category
        AND cg.area = o.area
    LEFT JOIN closed AS c
        ON cg.summary_date = c.summary_date
        AND cg.issue_category = c.issue_category
        AND cg.area = c.area
),
with_backlog AS (
    SELECT
        summary_date,
        issue_category,
        area,
        tickets_opened,
        tickets_closed,
        CAST(
            SUM(tickets_opened - tickets_closed) OVER (
                PARTITION BY issue_category, area
                ORDER BY summary_date
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS INTEGER
        ) AS tickets_open_eod
    FROM daily_joined
)
SELECT
    summary_date,
    issue_category,
    area,
    tickets_opened,
    tickets_closed,
    tickets_open_eod
FROM with_backlog
WHERE tickets_opened > 0
   OR tickets_closed > 0
   OR tickets_open_eod > 0
ORDER BY summary_date, issue_category, area;
