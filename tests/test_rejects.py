"""Integration test for row-level rejects and complete row accounting."""
import tempfile
import unittest
from pathlib import Path

import duckdb
import pandas as pd

from civicpulse import load_month as loader


class RejectsIntegrationTest(unittest.TestCase):
    def test_empty_raised_date_is_written_to_rejects_with_source_and_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp_path = Path(folder)
            source = tmp_path / "known_bad.csv"
            targets = tmp_path / "targets.csv"
            db = tmp_path / "test.duckdb"
            pd.DataFrame([{
                "REQ_NO": "TEST-BAD-001", "RAISED_ON": "", "COMPLETED_ON": "",
                "CATEGORY": "PLUMBING", "SITE": "ARAVALI HEIGHTS", "STATUS": "OPEN",
                "SOURCE": "APP", "RESIDENT": "Private Name", "MOBILE": "9999999999",
                "FLAT": "T1-101", "PRIORITY": "P2",
            }]).to_csv(source, index=False)
            pd.DataFrame({"SITE": ["ARAVALI HEIGHTS"]}).to_csv(targets, index=False)

            old_processed, old_logs = loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS
            loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS = tmp_path / "processed", tmp_path / "logs"
            try:
                result = loader.load_month(source, db, targets)
            finally:
                loader.DEFAULT_PROCESSED, loader.DEFAULT_LOGS = old_processed, old_logs

            self.assertEqual(result["rows_read"], 1)
            self.assertEqual(result["rows_loaded"], 0)
            self.assertEqual(result["rows_set_aside"], 1)
            self.assertTrue(result["accounting_check"])

            with duckdb.connect(str(db), read_only=True) as con:
                reject = con.execute("""
                    SELECT REASON_CODE, SOURCE_FILE, REQ_NO, RAW_RECORD,
                           REJECT_ID, REJECTED_AT
                    FROM rejected_requests
                """).fetchone()
            self.assertEqual(reject[0], "RC002")
            self.assertEqual(reject[1], "known_bad.csv")
            self.assertEqual(reject[2], "TEST-BAD-001")
            self.assertNotIn("Private Name", reject[3])
            self.assertNotIn("9999999999", reject[3])
            self.assertTrue(reject[4])
            self.assertIsNotNone(reject[5])


if __name__ == "__main__":
    unittest.main()
