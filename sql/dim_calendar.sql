-- Table: dim_calendar
-- Holds: Calendar date attributes covering the full span of ticket creation and closure dates.
-- Grain: One row per calendar_date.

CREATE OR REPLACE TABLE dim_calendar AS
WITH bounds AS (
    SELECT
        COALESCE(MIN(CAST(created_at AS DATE)), DATE '2025-11-01') AS min_date,
        COALESCE(
            GREATEST(
                MAX(CAST(created_at AS DATE)),
                COALESCE(MAX(CAST(closed_at AS DATE)), MAX(CAST(created_at AS DATE)))
            ),
            DATE '2026-10-31'
        ) AS max_date
    FROM tickets_clean
),
dates AS (
    SELECT CAST(gs.generate_series AS DATE) AS calendar_date
    FROM bounds, GENERATE_SERIES(bounds.min_date, bounds.max_date, INTERVAL 1 DAY) AS gs
)
SELECT
    calendar_date,
    CAST(YEAR(calendar_date) AS INTEGER) AS year,
    CAST(MONTH(calendar_date) AS INTEGER) AS month_num,
    STRFTIME(calendar_date, '%Y-%m') AS ticket_month,
    DAYNAME(calendar_date) AS day_of_week,
    calendar_date + CAST((7 - ISODOW(calendar_date)) AS INTEGER) AS week_ending
FROM dates
ORDER BY calendar_date;
