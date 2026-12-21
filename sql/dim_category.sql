-- dim_category: one row per normalized service-request category; grain = category.
-- Contract priority mapping is intentionally not inferred from entered priority values;
-- populate contract_priority only after the client-approved category-to-priority list is supplied.
CREATE OR REPLACE TABLE dim_category AS
SELECT
    row_number() OVER (ORDER BY category_name)::BIGINT AS category_key,
    category_name,
    CAST(NULL AS VARCHAR) AS contract_priority
FROM (
    SELECT DISTINCT upper(trim(CATEGORY)) AS category_name
    FROM stg_requests
    WHERE CATEGORY IS NOT NULL
      AND trim(CATEGORY) <> ''
      AND upper(trim(CATEGORY)) NOT IN ('TEST', 'AMENITY BOOKING', 'VISITOR PASS')
) c;
