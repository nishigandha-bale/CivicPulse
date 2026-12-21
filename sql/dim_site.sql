-- dim_site: one row per service site, including Unallocated for missing site values; grain = site.
CREATE OR REPLACE TABLE dim_site AS
WITH sites AS (
    SELECT DISTINCT coalesce(nullif(upper(trim(SITE)), ''), 'UNALLOCATED') AS site_name
    FROM stg_requests
    WHERE upper(trim(coalesce(CATEGORY, ''))) NOT IN ('TEST', 'AMENITY BOOKING', 'VISITOR PASS')
    UNION
    SELECT upper(trim(SITE)) AS site_name FROM stg_targets WHERE SITE IS NOT NULL AND trim(SITE) <> ''
)
SELECT
    row_number() OVER (ORDER BY s.site_name)::BIGINT AS site_key,
    s.site_name,
    try_cast(t.P1_HRS AS DOUBLE) AS p1_hours,
    try_cast(t.P2_HRS AS DOUBLE) AS p2_hours,
    try_cast(t.P3_HRS AS DOUBLE) AS p3_hours,
    upper(trim(t.HOURS_BASIS)) AS hours_basis,
    try_cast(t.P1_RATE AS DOUBLE) AS p1_penalty_rate_rs,
    try_cast(t.P2_RATE AS DOUBLE) AS p2_penalty_rate_rs,
    try_cast(t.P3_RATE AS DOUBLE) AS p3_penalty_rate_rs,
    try_cast(t.MONTHLY_CAP_RS AS DOUBLE) AS monthly_cap_rs
FROM sites s
LEFT JOIN stg_targets t ON upper(trim(t.SITE)) = s.site_name;
