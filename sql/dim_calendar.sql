-- dim_calendar: one row per calendar date spanning the valid request dates; grain = date.
CREATE OR REPLACE TABLE dim_calendar AS
WITH bounds AS (
    SELECT min(raised_at)::DATE AS min_date, max(coalesce(completed_at, raised_at))::DATE AS max_date
    FROM fact_request
)
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
    d::DATE AS calendar_date,
    year(d) AS calendar_year,
    month(d) AS calendar_month,
    monthname(d) AS month_name,
    day(d) AS day_of_month,
    dayofweek(d) AS day_of_week,
    isodow(d) AS iso_day_of_week,
    week(d) AS week_of_year,
    quarter(d) AS calendar_quarter
FROM bounds, generate_series(min_date, max_date, INTERVAL 1 DAY) AS g(d);
