-- Reproduce the three full-period KPI figures shown by the CivicPulse dashboard.
-- Expected result on the supplied 12-month loaded dataset:
-- requests_raised = 23888, completed = 21053, currently_open = 2835.

WITH dashboard_population AS (
    SELECT
        REQ_NO,
        UPPER(TRIM(COALESCE(STATUS, ''))) AS STATUS_NORM,
        COMPLETED_ON
    FROM raw_requests
    WHERE RAISED_ON >= TIMESTAMP '2025-11-01 00:00:00'
      AND RAISED_ON <  TIMESTAMP '2026-11-01 00:00:00'
),
request_level AS (
    SELECT
        REQ_NO,
        BOOL_OR(STATUS_NORM = 'COMPLETED' OR COMPLETED_ON IS NOT NULL) AS IS_COMPLETED
    FROM dashboard_population
    WHERE REQ_NO IS NOT NULL
    GROUP BY REQ_NO
)
SELECT
    COUNT(*) AS requests_raised,
    COUNT(*) FILTER (WHERE IS_COMPLETED) AS completed,
    COUNT(*) FILTER (WHERE NOT IS_COMPLETED) AS currently_open
FROM request_level;
