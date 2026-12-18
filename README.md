# CivicPulse – AEFS Data Loader (Rejects and Row Accounting)

This update completes the row-level rejects workflow for the CivicPulse ingestion pipeline.

## What the loader does

- Reads a monthly AEFS CSV and validates its required structure.
- Parses the mixed timestamp formats found in the supplied exports.
- Sets aside failing or out-of-scope rows in `rejected_requests`; it never silently drops or edits them.
- Assigns the reason codes documented in `docs/design.md` (RC001–RC011) where the corresponding validation can be established from the available input/reference data.
- Stores the source filename, reason code, explanation, a sanitized raw-record snapshot, unique reject ID and rejection timestamp for every rejected row.
- Excludes resident names and mobile numbers from rejects, logs and generated outputs.
- Keeps blank-site requests as `UNALLOCATED`, as required by the BRD.
- Loads accepted requests into DuckDB and writes a Parquet output.
- Appends a run-log row and data-quality counts by reason code.
- Re-loading the same source replaces that source's current loaded/rejected rows while retaining run history.

## Run

From the `CivicPulse` folder with Python 3.11+:

```powershell
python -m pip install -r requirements.txt
python -m pip install -e .
python -m civicpulse.load_month --file data/raw/AEFS_requests_2025_11.csv
```

## Reject table

`rejected_requests` contains:

- `REJECT_ID`, `RUN_ID`, `REQ_NO`, `SOURCE_FILE`
- `REASON_CODE`, `REASON_DESCRIPTION`, `RAW_RECORD`, `REJECTED_AT`

The reason-code definitions are maintained in `docs/design.md` under **4. Row-Check Reason Codes**. `RAW_RECORD` is deliberately sanitized to omit `RESIDENT` and `MOBILE`, consistent with the BRD privacy requirements.

## Required reconciliation

For every input file:

`ROWS_READ = ROWS_LOADED + ROWS_SET_ASIDE`

The loader checks this before writing and verifies the corresponding DuckDB row counts after loading. A deliberately blank `RAISED_ON` test row is expected to be rejected as `RC002`.

## Verify the repeat-load task

Run the integration tests from the project root with one command:

```powershell
python -m unittest discover -s tests -v
```

`tests/test_repeat_load.py` loads a deterministic November 2025 fixture twice into a temporary DuckDB database. It prints the row count after each load and asserts that the counts are identical, that the database contains no duplicate rows for the month, and that both attempts remain in the run log. The fixture is generated inside the test, so it does not require or expose the client raw files.

## Verify the rejects task

The same command also runs the row-level rejects integration test.

The test writes a one-row `known_bad.csv` fixture with an empty `RAISED_ON`, runs the loader, and verifies that `TEST-BAD-001` appears in `rejected_requests` with `RC002` and the source filename. It also verifies that resident name and mobile number are not copied into `RAW_RECORD`.

To inspect a reject in DuckDB:

```sql
SELECT REQ_NO, SOURCE_FILE, REASON_CODE, REASON_DESCRIPTION
FROM rejected_requests
WHERE REQ_NO = 'TEST-BAD-001';
```

## Notes

- The category-to-priority mapping is an outstanding client dependency in the BRD; this loader does not invent that mapping.
- Site names are checked against the targets file, with the documented aliases resolved. Empty site values are retained as `UNALLOCATED`.
- Raw source files are retained unchanged and must not be committed to version control.
