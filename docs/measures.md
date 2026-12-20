# AEFS service measures — Release 1.0

**Purpose:** This is the single agreed-definition candidate for the five measures required by BRD R10–R14. All dashboard, daily-table and report calculations must call the central functions in `src/civicpulse/measures.py`; do not reimplement the calculations in separate reports.

**Reporting population:** Distinct service requests in the selected raised-date, site and category slice. Exclude TEST records, amenity bookings and visitor passes. A request logged through more than one channel counts once by `REQ_NO`. A blank site is retained as `UNALLOCATED`. Resident names and mobile numbers are never used in these measures or displayed.

## Five measure definitions

| Measure name | One-line definition |
|---|---|
| **Request volume** | Count of distinct request numbers (`REQ_NO`) raised in the selected reporting slice, regardless of current status. |
| **Median time to complete (hours)** | Median elapsed time from `RAISED_ON` to `COMPLETED_ON`, in hours, for completed requests with a valid non-negative duration. |
| **90th percentile time to complete (hours)** | 90th percentile of the same valid completed-request durations, in hours, using linear interpolation (pandas `quantile(0.90, interpolation="linear")`). |
| **Open requests / backlog** | Count of distinct requests whose current status is not `COMPLETED`; `OPEN`, `ASSIGNED` and `ON HOLD` are included. |
| **Share completed within contract time** | Completed requests whose valid completion duration is less than or equal to the site's allowed time, divided by all completed requests with both a valid duration and valid contract allowance. Display as a percentage. |

## Calculation rules and qualifications

1. `REQ_NO` is the distinct counting key. Duplicate channel rows are resolved upstream; the first valid row is retained by the loader.
2. A request is completed when `STATUS` is `COMPLETED` (case-insensitive) or `COMPLETED_ON` is populated, matching the current dashboard's completion rule.
3. The completion clock starts at `RAISED_ON`. Clock-hours contracts use elapsed hours. Working-hours contracts must use a duration calculated on the client-approved working-hours calendar.
4. The client must confirm the definition of working hours for applicable sites (BRD Open Point 2). Until confirmed, working-hours SLA percentages and breach/penalty calculations must be marked provisional, not silently calculated as clock hours.
5. Category-to-priority mapping must be supplied/approved by the client (BRD Open Point 3). Contract allowance is selected by site and approved priority.
6. Missing/invalid duration or allowance is excluded from the relevant duration/SLA denominator, not treated as zero.
7. Historical time on hold cannot be derived from the current-status-only export. Report current on-hold count separately; do not claim it is historical hold duration or attribute historical SLA time to hold without client-approved event data (BRD Open Point 5).
8. The five definitions are proposed for client agreement. They have **not** been approved by the client in this repository.

## Dashboard review figures — full loaded period

The following three review figures are taken from the dashboard's default full-period view (1 November 2025 to 31 October 2026; all categories and all sites) using the currently loaded 12-month dataset.

| Dashboard figure | Exact value |
|---|---:|
| Requests raised | **23,888** |
| Completed | **21,053** |
| Currently open | **2,835** |

The three figures are mutually consistent: `21,053 + 2,835 = 23,888`. The separate current on-hold KPI is 1,129 and is included within currently open; it is not one of the three review figures recorded above.

### Reproducing SQL

Run this query against `data/civicpulse.duckdb` after loading all twelve monthly files. A standalone copy is saved at `sql/review_figures.sql`. It matches the dashboard's default date/site/category selection and completion logic. The query returns the three figures above.

```sql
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
    -- The loader enforces one accepted row per REQ_NO. DISTINCT also makes
    -- the query robust to an accidental repeated row in the reporting table.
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
```

**Reconciliation check:** the query must satisfy `requests_raised = completed + currently_open`. If the figures change after a reload, retain the new query output and update this record with the date, dataset version and reason for the change.

## Client agreement status

Please send the five names and definitions above to Rohit Sehrawat through the Team Workspace and request written confirmation or corrections. Save the client's reply in the repository (for example, `docs/client_measure_approval.md`) and update this document only after the reply is received. No client response or approval is represented here.
