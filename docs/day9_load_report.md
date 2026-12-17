# Day 9 – November 2025 monthly load preparation

## Input inspection
- Source file: `AEFS_requests_2025_11.csv`
- Rows read: **2,321**
- Columns: REQ_NO, RAISED_ON, COMPLETED_ON, CATEGORY, SITE, STATUS, SOURCE, RESIDENT, MOBILE, FLAT, PRIORITY

## Row accounting preview
| Measure | Count |
|---|---:|
| Rows read | 2,321 |
| Rows loaded (expected) | 1,882 |
| Rows set aside (expected) | 439 |
| Loaded + set aside | 2,321 |

**Reconciliation:** 2,321 = 1,882 + 439 ✓

## Set-aside reasons
| REASON_CODE   | REASON_DESCRIPTION                                                |   ROW_COUNT |
|:--------------|:------------------------------------------------------------------|------------:|
| RC003         | Completion timestamp is earlier than raised timestamp.            |          15 |
| RC008         | Duplicate request number; first occurrence retained.              |          55 |
| RC009         | TEST record is not a service request.                             |          12 |
| RC010         | Amenity booking or visitor pass is outside service-request scope. |         357 |

## Important execution status
The Python loader and one-command PowerShell wrapper have been added. The current execution environment does not have DuckDB installed and cannot reach the package index, so the DuckDB database write itself could not be run or verified here. `load_run_log_preview.csv` is explicitly a preview, not a successful database run. After installing the requirements, run the command in the README; it creates `data/civicpulse.duckdb`, appends the real `load_run_log` row, writes the Parquet output and exports the real run log.
