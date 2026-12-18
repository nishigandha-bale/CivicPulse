# CivicPulse – AEFS Monthly Data Loader

## Task: Load and check all twelve monthly files

The project includes the twelve original monthly exports from November 2025 through October 2026, plus `AEFS_requests_targets.csv`, under `data/raw/`.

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

The temporary verification databases are removed after the check. The normal load command writes `data/civicpulse.duckdb`, monthly Parquet files under `data/processed/`, quality summaries under `logs/`, and the run log at `logs/load_run_log.csv`.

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
