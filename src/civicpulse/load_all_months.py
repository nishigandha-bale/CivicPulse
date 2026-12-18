"""Load all twelve AEFS monthly exports in one command.

Run from the CivicPulse project root:
    python -m pip install -r requirements.txt
    python -m pip install -e .
    python -m civicpulse.load_all_months

Order-independence check:
    python -m civicpulse.load_all_months --verify-order
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import duckdb

from civicpulse import load_month as loader

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "civicpulse.duckdb"
MONTH_FILES = sorted(RAW_DIR.glob("AEFS_requests_20??_??.csv"))
TARGETS = RAW_DIR / "AEFS_requests_targets.csv"


def load_sequence(files: list[Path], db_path: Path, output_root: Path) -> dict:
    processed = output_root / "processed"
    logs = output_root / "logs"
    old_processed, old_logs = loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS
    loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS = processed, logs
    try:
        results = [
            loader.load_month(path, db_path, TARGETS)
            for path in files
        ]
    finally:
        loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS = old_processed, old_logs

    with duckdb.connect(str(db_path), read_only=True) as con:
        duplicate_count = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT REQ_NO
                FROM raw_requests
                GROUP BY REQ_NO
                HAVING COUNT(*) > 1
            )
        """).fetchone()[0]
        month_counts = con.execute("""
            SELECT LOAD_MONTH, COUNT(*) AS ROW_COUNT
            FROM raw_requests
            GROUP BY LOAD_MONTH
            ORDER BY LOAD_MONTH
        """).fetchall()
        run_log = con.execute("""
            SELECT MONTH, COUNT(*) AS RUNS
            FROM load_run_log
            GROUP BY MONTH
            ORDER BY MONTH
        """).fetchall()
        totals = con.execute("""
            SELECT COUNT(*) FROM raw_requests
        """).fetchone()[0]
        rejects = con.execute("""
            SELECT COUNT(*) FROM rejected_requests
        """).fetchone()[0]

    expected_months = {p.stem.replace("AEFS_requests_", "") for p in files}
    logged_months = {month for month, runs in run_log if runs == 1}
    if duplicate_count != 0:
        raise AssertionError(f"Duplicate request keys remain: {duplicate_count}")
    if set(dict(run_log)) != expected_months or logged_months != expected_months:
        raise AssertionError(f"Run log must contain exactly one run per month: {run_log}")
    if len(month_counts) != 12:
        raise AssertionError(f"Expected 12 loaded months, found {len(month_counts)}")
    if any(not result["accounting_check"] for result in results):
        raise AssertionError("At least one file failed row accounting.")

    return {
        "database": str(db_path),
        "monthly_rows": month_counts,
        "run_log_months": run_log,
        "total_loaded": totals,
        "total_set_aside": rejects,
        "duplicate_request_keys": duplicate_count,
        "files_loaded": len(results),
        "row_accounting_passed": True,
    }


def verify_order_independence(files: list[Path]) -> dict:
    with tempfile.TemporaryDirectory(prefix="civicpulse_order_check_") as temp:
        root = Path(temp)
        forward = load_sequence(files, root / "forward.duckdb", root / "forward")
        reverse = load_sequence(list(reversed(files)), root / "reverse.duckdb", root / "reverse")
        if forward["total_loaded"] != reverse["total_loaded"]:
            raise AssertionError("Forward and reverse total row counts differ.")
        if forward["monthly_rows"] != reverse["monthly_rows"]:
            raise AssertionError("Forward and reverse monthly row counts differ.")
        if forward["total_set_aside"] != reverse["total_set_aside"]:
            raise AssertionError("Forward and reverse reject counts differ.")
        return {
            "status": "PASS",
            "forward": forward,
            "reverse": reverse,
            "same_final_row_counts": True,
            "zero_duplicate_request_keys": True,
            "one_run_per_month_in_each_run_log": True,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Load all 12 AEFS monthly files.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument(
        "--verify-order", action="store_true",
        help="Load into two temporary databases, forward and reverse, then compare."
    )
    args = parser.parse_args()

    if len(MONTH_FILES) != 12:
        raise SystemExit(
            f"Expected 12 monthly CSV files in {RAW_DIR}; found {len(MONTH_FILES)}."
        )
    if not TARGETS.exists():
        raise SystemExit(f"Targets reference file not found: {TARGETS}")

    if args.verify_order:
        result = verify_order_independence(MONTH_FILES)
    else:
        result = load_sequence(MONTH_FILES, args.db, ROOT)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
