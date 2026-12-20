-- Table: dim_targets
-- Holds: SLA target resolution hours for HOME and BUSINESS plans by canonical fault category.
-- Grain: One row per canonical issue_category.

CREATE OR REPLACE TABLE dim_targets AS
SELECT
    TRIM(ISSUE) AS issue_category,
    CAST(HOME_HRS AS BIGINT) AS home_hrs,
    CAST(BUSINESS_HRS AS BIGINT) AS business_hrs
FROM read_csv_auto('data/raw/TB_tickets_targets.csv', header = true)
ORDER BY issue_category;
