# CivicPulse – AEFS Monthly Data Loader

## Task: Load and check all twelve monthly files

The original monthly exports and targets file are supplied separately in `AEFS_requests_Nov25_Oct26.zip`. The packaged dashboard includes the twelve privacy-safe processed Parquet partitions under `processed/`; raw resident data is intentionally excluded from this delivery ZIP.

### 1. Install dependencies

Run these commands from the `CivicPulse` folder in PowerShell:

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
```

### 2. Load all twelve files

```powershell
python -m civicpulse.load_all_months
```

The loader processes the twelve files in chronological order. Each file is loaded through the existing row-validation loader. A repeated source file replaces that month's current loaded and rejected rows, while the run history is retained.

### 3. Verify forward and reverse loading

```powershell
python -m civicpulse.load_all_months --verify-order
```

This verification creates two temporary DuckDB databases, loads one in chronological order and the other in reverse order, and checks:

- twelve monthly partitions are present;
- each run log contains exactly one successful run for each month;
- `ROWS_READ = ROWS_LOADED + ROWS_SET_ASIDE` for every file;
- no duplicate `REQ_NO` remains in the loaded table;
- forward and reverse loads have identical per-month and total row counts.

The temporary verification databases are removed after the check. The normal load command writes `data/civicpulse.duckdb`, monthly Parquet files under `processed/`, quality summaries under `logs/`, and the run log at `logs/load_run_log.csv`.

### 4. Useful SQL checks

```sql
-- All twelve months and their final loaded row counts
SELECT LOAD_MONTH, COUNT(*) AS ROW_COUNT
FROM raw_requests
GROUP BY LOAD_MONTH
ORDER BY LOAD_MONTH;

-- Must return zero rows
SELECT REQ_NO, COUNT(*) AS ROW_COUNT
FROM raw_requests
GROUP BY REQ_NO
HAVING COUNT(*) > 1;

-- Must show one run for each month after a clean 12-file load
SELECT MONTH, COUNT(*) AS RUNS
FROM load_run_log
GROUP BY MONTH
ORDER BY MONTH;

-- Row accounting by load
SELECT FILE_NAME, ROWS_READ, ROWS_LOADED, ROWS_SET_ASIDE,
       ROWS_READ - ROWS_LOADED - ROWS_SET_ASIDE AS DIFFERENCE
FROM load_run_log
ORDER BY MONTH;
```

### Important data-handling note

The source exports are retained unchanged in `data/raw/` for this local task. They contain personal resident information. Do not commit the raw CSV files, DuckDB database, or generated extracts to a public repository. Resident names and mobile numbers are excluded from the loader's rejected-record snapshots and operational logs.


## 5. Streamlit dashboard

The Streamlit dashboard is in `app.py`. It provides:
- date range, category and area/site filters;
- KPI cards for raised, completed, open and on-hold requests;
- a ranked site table (ranked by request volume);
- category volume chart;
- daily raised/completed trend;
- an event-based estimated backlog trend.

### Run locally

From the `CivicPulse` project folder:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit prints a local URL, usually `http://localhost:8501`. Open it in a browser.

### Publish to a web address

1. Push the project source to a private GitHub repository.
2. Deploy the repository with Streamlit Community Cloud (or an approved hosting service).
3. Set the app entry point to `app.py`.
4. Ensure the deployment has access to the prepared analytics-safe DuckDB database or Parquet files.
5. Do not upload `data/raw/*.csv`, resident data, or any file containing resident names/mobile numbers to a public repository.

The app reads only analytics-safe columns. If the DuckDB file is unavailable, it falls back to the processed Parquet files.

### Dashboard interpretation

The ranked table is ordered by request volume, not by SLA penalty. The backlog line is explicitly labelled as an event-based estimate because the supplied exports contain current status only and do not provide historical daily status snapshots. Historical hold duration, working-hour calculations and category-to-priority mapping remain subject to the BRD's open points.


## 6. Measure definitions and review figures

See [`docs/measures.md`](docs/measures.md) for the five central measure definitions, calculation qualifications, the three exact default-dashboard review figures and a SQL query that reproduces them. A ready-to-send Team Workspace approval message is in [`docs/client_measure_agreement_message.md`](docs/client_measure_agreement_message.md).

The five definitions are proposals pending written client confirmation; this package does not claim that a client reply has been received.
