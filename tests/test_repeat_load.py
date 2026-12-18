"""Integration test: loading the same month twice must not duplicate rows."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import duckdb
import pandas as pd

from civicpulse import load_month as loader


class RepeatLoadIntegrationTest(unittest.TestCase):
    def test_loading_same_month_twice_keeps_row_count_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            source = tmp_path / "AEFS_requests_2025_11.csv"
            targets = tmp_path / "targets.csv"
            db = tmp_path / "repeat_load.duckdb"

            # A small, deterministic monthly export keeps this test independent
            # of private client data and suitable for local runs and CI.
            pd.DataFrame([
                {
                    "REQ_NO": "AE-REPEAT-001", "RAISED_ON": "01-11-2025 09:00",
                    "COMPLETED_ON": "01-11-2025 10:00", "CATEGORY": "PLUMBING",
                    "SITE": "ARAVALI HEIGHTS", "STATUS": "COMPLETED",
                    "SOURCE": "APP", "RESIDENT": "Private Name", "MOBILE": "9999999999",
                    "FLAT": "T1-101", "PRIORITY": "P2",
                },
                {
                    "REQ_NO": "AE-REPEAT-002", "RAISED_ON": "02-11-2025 11:00",
                    "COMPLETED_ON": "", "CATEGORY": "ELECTRICAL",
                    "SITE": "ARAVALI HEIGHTS", "STATUS": "OPEN",
                    "SOURCE": "HELPDESK", "RESIDENT": "Another Private Name",
                    "MOBILE": "8888888888", "FLAT": "T2-202", "PRIORITY": "P1",
                },
            ]).to_csv(source, index=False)
            pd.DataFrame({"SITE": ["ARAVALI HEIGHTS"]}).to_csv(targets, index=False)

            old_processed, old_logs = loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS
            loader.DEFAULT_PROCESSED = tmp_path / "processed"
            loader.DEFAULT_LOGS = tmp_path / "logs"
            try:
                first_run = loader.load_month(source, db, targets)
                with duckdb.connect(str(db), read_only=True) as con:
                    first_count = con.execute(
                        "SELECT COUNT(*) FROM raw_requests WHERE SOURCE_FILE = ?",
                        [source.name],
                    ).fetchone()[0]

                second_run = loader.load_month(source, db, targets)
                with duckdb.connect(str(db), read_only=True) as con:
                    second_count = con.execute(
                        "SELECT COUNT(*) FROM raw_requests WHERE SOURCE_FILE = ?",
                        [source.name],
                    ).fetchone()[0]
                    run_count = con.execute(
                        "SELECT COUNT(*) FROM load_run_log WHERE FILE_NAME = ?",
                        [source.name],
                    ).fetchone()[0]
            finally:
                loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS = old_processed, old_logs

            print(f"First load row count:  {first_count}")
            print(f"Second load row count: {second_count}")

            self.assertEqual(first_run["rows_loaded"], second_run["rows_loaded"])
            self.assertEqual(first_count, second_count)
            self.assertEqual(second_count, second_run["rows_loaded"])
            self.assertEqual(run_count, 2, "Both load attempts should be recorded in the run log.")


if __name__ == "__main__":
    unittest.main()
