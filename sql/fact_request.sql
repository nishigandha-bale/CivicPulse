-- fact_request: one canonical row per request number; grain = request.
-- Resident names and mobile numbers are deliberately excluded. Raw files remain unchanged.
CREATE OR REPLACE TABLE fact_request AS
WITH parsed AS (
    SELECT
        trim(REQ_NO) AS request_no,
        try_strptime(trim(RAISED_ON), ['%d-%m-%Y %H:%M', '%d/%m/%y %I:%M %p', '%d/%m/%Y %I:%M %p', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S']) AS raised_at,
        try_strptime(nullif(trim(COMPLETED_ON), ''), ['%d-%m-%Y %H:%M', '%d/%m/%y %I:%M %p', '%d/%m/%Y %I:%M %p', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S']) AS completed_at,
        upper(trim(CATEGORY)) AS category_name,
        coalesce(nullif(upper(trim(SITE)), ''), 'UNALLOCATED') AS site_name,
        upper(trim(STATUS)) AS status,
        upper(trim(SOURCE)) AS source_channel,
        upper(trim(PRIORITY)) AS priority_entered,
        upper(trim(FLAT)) AS flat_reference
    FROM stg_requests
), eligible AS (
    SELECT * FROM parsed
    WHERE request_no IS NOT NULL AND request_no <> ''
      AND category_name IS NOT NULL
      AND category_name NOT IN ('TEST', 'AMENITY BOOKING', 'VISITOR PASS')
), deduplicated AS (
    SELECT *, row_number() OVER (
        PARTITION BY request_no
        ORDER BY (completed_at IS NOT NULL) DESC, (raised_at IS NOT NULL) DESC, raised_at DESC NULLS LAST
    ) AS duplicate_rank
    FROM eligible
), canonical AS (
    SELECT * EXCLUDE (duplicate_rank) FROM deduplicated WHERE duplicate_rank = 1
)
SELECT
    c.request_no,
    c.raised_at,
    c.completed_at,
    c.raised_at::DATE AS raised_date,
    c.completed_at::DATE AS completed_date,
    dc.category_key,
    ds.site_key,
    c.category_name,
    c.site_name,
    c.status,
    c.source_channel,
    c.priority_entered,
    c.flat_reference,
    date_diff('second', c.raised_at, c.completed_at) / 3600.0 AS completion_hours,
    (c.completed_at IS NULL) AS is_open
FROM canonical c
JOIN dim_category dc ON dc.category_name = c.category_name
JOIN dim_site ds ON ds.site_name = c.site_name
WHERE c.raised_at IS NOT NULL
  AND (c.completed_at IS NULL OR c.completed_at >= c.raised_at);
