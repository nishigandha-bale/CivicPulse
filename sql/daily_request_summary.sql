-- daily_request_summary: one row per calendar date, category and site; grain = date x category x site.
-- opened_count and completed_count are daily flows; open_end_of_day_count is an end-of-day snapshot.
CREATE OR REPLACE TABLE daily_request_summary AS
SELECT
    cal.calendar_date,
    f.category_key,
    f.site_key,
    f.category_name,
    f.site_name,
    count(*) FILTER (WHERE f.raised_date = cal.calendar_date) AS opened_count,
    count(*) FILTER (WHERE f.completed_date = cal.calendar_date) AS completed_count,
    count(*) FILTER (
        WHERE f.raised_date <= cal.calendar_date
          AND (f.completed_date IS NULL OR f.completed_date > cal.calendar_date)
    ) AS open_end_of_day_count
FROM dim_calendar cal
CROSS JOIN (SELECT DISTINCT category_key, site_key, category_name, site_name FROM fact_request) combos
JOIN fact_request f
  ON f.category_key = combos.category_key AND f.site_key = combos.site_key
GROUP BY cal.calendar_date, f.category_key, f.site_key, f.category_name, f.site_name;
