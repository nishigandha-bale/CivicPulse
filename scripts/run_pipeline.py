"""Build CivicPulse DuckDB analytical tables from the supplied monthly-export ZIP."""
from __future__ import annotations
import argparse
import csv
import io
import zipfile
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SQL_ORDER = [
    "dim_category.sql",
    "dim_site.sql",
    "fact_request.sql",
    "dim_calendar.sql",
    "daily_request_summary.sql",
]
# PII columns are never registered in DuckDB or written to the repository database.
SAFE_COLUMNS = ["REQ_NO", "RAISED_ON", "COMPLETED_ON", "CATEGORY", "SITE", "STATUS", "SOURCE", "FLAT", "PRIORITY"]


def read_inputs(zip_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    request_frames: list[pd.DataFrame] = []
    rows_read = 0
    with zipfile.ZipFile(zip_path) as archive:
        request_files = sorted(n for n in archive.namelist() if n.lower().endswith(".csv") and "targets" not in n.lower())
        target_files = [n for n in archive.namelist() if n.lower().endswith("targets.csv")]
        if len(request_files) != 12 or len(target_files) != 1:
            raise ValueError(f"Expected 12 monthly files and one targets file; found {len(request_files)} and {len(target_files)}")
        for name in request_files:
            with archive.open(name) as raw:
                frame = pd.read_csv(raw, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            missing = set(SAFE_COLUMNS) - set(frame.columns)
            if missing:
                raise ValueError(f"{name} is missing columns: {sorted(missing)}")
            rows_read += len(frame)
            request_frames.append(frame[SAFE_COLUMNS].copy())
        with archive.open(target_files[0]) as raw:
            targets = pd.read_csv(raw, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return pd.concat(request_frames, ignore_index=True), targets, rows_read


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Path to AEFS_requests_Nov25_Oct26.zip")
    parser.add_argument("--db", type=Path, default=ROOT / "output" / "civicpulse.duckdb")
    args = parser.parse_args()
    if not args.input.is_file():
        raise FileNotFoundError(args.input)

    requests, targets, rows_read = read_inputs(args.input)
    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(args.db))
    try:
        con.register("requests_df", requests)
        con.register("targets_df", targets)
        con.execute("CREATE OR REPLACE TEMP TABLE stg_requests AS SELECT * FROM requests_df")
        con.execute("CREATE OR REPLACE TEMP TABLE stg_targets AS SELECT * FROM targets_df")
        for filename in SQL_ORDER:
            sql_path = ROOT / "sql" / filename
            con.execute(sql_path.read_text(encoding="utf-8"))
        checks = {
            "dim_category": con.execute("SELECT count(*) FROM dim_category").fetchone()[0],
            "dim_site": con.execute("SELECT count(*) FROM dim_site").fetchone()[0],
            "dim_calendar": con.execute("SELECT count(*) FROM dim_calendar").fetchone()[0],
            "fact_request": con.execute("SELECT count(*) FROM fact_request").fetchone()[0],
            "daily_request_summary": con.execute("SELECT count(*) FROM daily_request_summary").fetchone()[0],
        }
        invalid_dates = con.execute("SELECT count(*) FROM stg_requests WHERE try_strptime(trim(RAISED_ON), ['%d-%m-%Y %H:%M','%d/%m/%y %I:%M %p','%d/%m/%Y %I:%M %p','%Y-%m-%dT%H:%M:%S','%Y-%m-%d %H:%M:%S']) IS NULL").fetchone()[0]
        print(f"Rows read from monthly files: {rows_read:,}")
        print("Tables created:")
        for name, count in checks.items():
            print(f"  {name}: {count:,} rows")
        print(f"Rows with unparsed RAISED_ON: {invalid_dates:,}")
        print(f"DuckDB database: {args.db}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
