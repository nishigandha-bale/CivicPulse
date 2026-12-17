# CivicPulse – Monthly AEFS Data Loader

This update implements the first end-to-end monthly load for **November 2025**.

## What the loader does

- Reads the monthly CSV with pandas and validates the required file structure.
- Parses the mixed date formats found in the source.
- Sets aside invalid records, TEST rows, amenity bookings, visitor passes and duplicate request numbers with reason codes.
- Keeps blank-site requests as `UNALLOCATED`, as required by the BRD.
- Does not write resident names or mobile numbers into DuckDB, rejects, run logs or exports.
- Loads accepted requests into DuckDB and writes a Parquet output.
- Appends a run-log row and a data-quality count by reason code.
- Re-loading the same monthly source replaces that month's loaded/rejected records instead of duplicating them; the run history remains available.

## Project setup (Python 3.11+)

Extract the project and source data. The first monthly CSV and targets reference file are already in `data/raw/`.

In PowerShell, from the `CivicPulse` folder, run:

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m civicpulse.load_month --file data/raw/AEFS_requests_2025_11.csv
```

Or run the project wrapper:

```powershell
.\pipeline.ps1
```

The wrapper performs dependency installation and executes the November 2025 load in one command.

## Outputs

| Output | Purpose |
|---|---|
| `data/civicpulse.duckdb` | DuckDB database with `raw_requests`, `rejected_requests`, and `load_run_log` |
| `data/processed/AEFS_requests_2025_11.parquet` | Accepted November 2025 records |
| `logs/load_run_log.csv` | Run history, including rows read, loaded, set aside and duration |
| `logs/AEFS_requests_2025_11_quality_by_reason.csv` | Rejection/exclusion counts by reason code |

## Required reconciliation

For each run:

`ROWS_READ = ROWS_LOADED + ROWS_SET_ASIDE`

The loader checks this before writing and verifies the resulting DuckDB row counts after the load.

## Validation / interpretation notes

- Category-to-priority mapping has not been invented; source priority is retained as supplied. The BRD lists the mapping as an open client dependency.
- The target file is used to validate site names and resolve the documented common aliases. Empty site values are retained as `UNALLOCATED`.
- This first task loads one month only. The other monthly exports are intentionally not loaded yet.
- Source CSVs are retained unchanged in `data/raw/`. Do not commit raw source data to version control.
