-- Table: dim_categories
-- Holds: In-scope broadband fault categories with their HOME and BUSINESS SLA hour targets.
-- Grain: One row per canonical fault issue_category.

CREATE OR REPLACE TABLE dim_categories AS
SELECT
    issue_category,
    home_hrs AS home_sla_hours,
    business_hrs AS business_sla_hours,
    TRUE AS is_in_scope
FROM dim_targets
ORDER BY issue_category;
