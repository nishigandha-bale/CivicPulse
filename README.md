# CivicPulse – SQL fact, dimensions and daily table

This package contains documented DuckDB SQL files and a Python runner for the Aravali Estates Facility Services request exports.

## Tables built

| SQL file | Table | Grain |
|---|---|---|
| `sql/fact_request.sql` | `fact_request` | One canonical row per request number |
| `sql/dim_category.sql` | `dim_category` | One row per normalized category |
| `sql/dim_site.sql` | `dim_site` | One row per site, including `UNALLOCATED` |
| `sql/dim_calendar.sql` | `dim_calendar` | One row per calendar date |
| `sql/daily_request_summary.sql` | `daily_request_summary` | Date × category × site |

The daily table contains requests opened, completed and still open at end of day. All SQL is executed by `scripts/run_pipeline.py` in dependency order.

## Run in VS Code / terminal

1. Install Python 3.11 or later.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:
   - Windows PowerShell: `py -3.11 -m venv .venv` then `.venv\\Scripts\\Activate.ps1`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install packages: `python -m pip install -r requirements.txt`
5. Keep the supplied `AEFS_requests_Nov25_Oct26.zip` outside version control and run:
   `python scripts/run_pipeline.py --input "C:/path/to/AEFS_requests_Nov25_Oct26.zip"`
6. The database is created at `output/civicpulse.duckdb`.

## Data handling and known requirement dependency

- Resident and mobile columns are excluded before data is registered with DuckDB. Do not commit raw exports or generated databases to Git.
- TEST, amenity booking and visitor pass rows are excluded from service-request measures, per the BRD.
- Duplicate request numbers are reduced to one canonical record; completed records are preferred when duplicates exist.
- Missing sites are retained as `UNALLOCATED`.
- `dim_category.contract_priority` is deliberately NULL until the client-approved category-to-priority mapping is supplied. The BRD identifies this mapping as an open point; entered priority is retained separately in the fact table and is not silently treated as the contract priority.
- The BRD also identifies completion timestamp reliability, working-hours definition and hold-duration measurement as open points. This first table build does not invent answers to those contract questions.

## Repository hygiene

Recommended `.gitignore` entries:

```gitignore
.venv/
__pycache__/
output/
data/raw/
*.duckdb
*.wal
```
