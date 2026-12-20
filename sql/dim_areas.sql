-- Table: dim_areas
-- Holds: Canonical service areas across Tarang Broadband operations, including 'Unallocated'.
-- Grain: One row per distinct canonical area_name.

CREATE OR REPLACE TABLE dim_areas AS
WITH all_areas AS (
    SELECT DISTINCT area AS area_name
    FROM tickets_clean
    UNION
    SELECT 'Unallocated' AS area_name
)
SELECT
    area_name,
    (area_name = 'Unallocated') AS is_unallocated
FROM all_areas
ORDER BY area_name;
