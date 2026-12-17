"""Load one AEFS monthly CSV into DuckDB with auditable row accounting.

Usage:
    python -m civicpulse.load_month --file data/raw/AEFS_requests_2025_11.csv
"""
from __future__ import annotations

import argparse
import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = PROJECT_ROOT / "data" / "civicpulse.duckdb"
DEFAULT_RAW = PROJECT_ROOT / "data" / "raw"
DEFAULT_PROCESSED = PROJECT_ROOT / "data" / "processed"
DEFAULT_LOGS = PROJECT_ROOT / "logs"

REQUIRED_COLUMNS = [
    "REQ_NO", "RAISED_ON", "COMPLETED_ON", "CATEGORY", "SITE",
    "STATUS", "SOURCE", "RESIDENT", "MOBILE", "FLAT", "PRIORITY",
]
SITE_ALIASES = {
    "ARAVALI HTS S-57": "ARAVALI HEIGHTS",
    "ARAVALI HTS": "ARAVALI HEIGHTS",
    "THE GROVE": "THE GROVE",
    "GROVE": "THE GROVE",
    "PALM COURT S-65": "PALM COURT",
}
NON_SERVICE_CATEGORIES = {"AMENITY BOOKING", "VISITOR PASS"}
DATE_FORMATS = (
    "%d-%m-%Y %H:%M",
    "%d/%m/%y %I:%M %p",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M",
)

def clean_text(value) -> str:
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()

def parse_timestamp(value):
    text = clean_text(value)
    if not text:
        return pd.NaT
    for fmt in DATE_FORMATS:
        try:
            return pd.Timestamp(datetime.strptime(text, fmt))
        except ValueError:
            pass
    try:
        return pd.to_datetime(text, errors="coerce", dayfirst=True)
    except (ValueError, TypeError):
        return pd.NaT

def read_targets(path: Path) -> set[str]:
    if not path.exists():
        raise FileNotFoundError(f"Targets file not found: {path}")
    targets = pd.read_csv(path)
    if "SITE" not in targets.columns:
        raise ValueError("Targets file must contain a SITE column.")
    return {clean_text(x).upper() for x in targets["SITE"].dropna()}

def safe_record(row: dict) -> str:
    # Personal identifiers are deliberately excluded from rejects and logs.
    sanitized = {k: v for k, v in row.items() if k not in {"RESIDENT", "MOBILE"}}
    return json.dumps(sanitized, ensure_ascii=False, default=str)

def load_month(file_path: Path, db_path: Path, targets_path: Path) -> dict:
    started = time.perf_counter()
    started_at = datetime.now(timezone.utc).replace(tzinfo=None)
    run_id = str(uuid.uuid4())
    file_path = file_path.resolve()
    if not file_path.exists():
        raise FileNotFoundError(file_path)

    frame = pd.read_csv(file_path, dtype=str, keep_default_na=False)
    rows_read = len(frame)

    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    structure_error = bool(missing)
    # Preserve row-level accountability even when a CSV is missing columns.
    # Missing fields are represented as blank in the sanitized reject snapshot;
    # no source values are overwritten or corrected in the original file.
    for column in missing:
        frame[column] = ""
    frame = frame[REQUIRED_COLUMNS].copy()
    target_sites = read_targets(targets_path)

    loaded_rows, rejected_rows = [], []
    seen_request_ids = set()

    for _, source_row in frame.iterrows():
        row = {c: clean_text(source_row[c]) for c in REQUIRED_COLUMNS}
        reason = None
        req_no = row["REQ_NO"].upper()
        category = row["CATEGORY"].upper()
        site_raw = row["SITE"].upper()
        status = row["STATUS"].upper()

        raised = parse_timestamp(row["RAISED_ON"])
        completed = parse_timestamp(row["COMPLETED_ON"])

        if structure_error:
            reason = ("RC011", f"Input file is missing required columns: {', '.join(missing)}")
        elif not req_no:
            reason = ("RC001", "Request number is missing.")
        elif pd.isna(raised):
            reason = ("RC002", "Raised timestamp is blank or cannot be parsed.")
        elif not category:
            reason = ("RC004", "Category is blank.")
        elif category == "TEST":
            reason = ("RC009", "TEST record is not a service request.")
        elif category in NON_SERVICE_CATEGORIES:
            reason = ("RC010", "Amenity booking or visitor pass is outside service-request scope.")
        elif not pd.isna(completed) and completed < raised:
            reason = ("RC003", "Completion timestamp is earlier than raised timestamp.")
        elif status not in {"COMPLETED", "OPEN", "ON HOLD", "ASSIGNED"}:
            reason = ("RC006", f"Unrecognised status: {status}")
        elif row["PRIORITY"].upper() not in {"P1", "P2", "P3", "URGENT", "HIGH"}:
            reason = ("RC007", f"Blank or unrecognised priority: {row['PRIORITY']}")
        elif req_no in seen_request_ids:
            reason = ("RC008", "Duplicate request number; first occurrence retained.")

        site = SITE_ALIASES.get(site_raw, site_raw)
        if reason is None and site and site not in target_sites:
            reason = ("RC005", f"Site does not match the targets reference: {site_raw}")

        if reason:
            rejected_rows.append({
                "REJECT_ID": str(uuid.uuid4()),
                "RUN_ID": run_id,
                "REQ_NO": req_no or None,
                "SOURCE_FILE": file_path.name,
                "REASON_CODE": reason[0],
                "REASON_DESCRIPTION": reason[1],
                "RAW_RECORD": safe_record(row),
                "REJECTED_AT": datetime.now(timezone.utc).replace(tzinfo=None),
            })
            continue

        seen_request_ids.add(req_no)
        # A blank site is explicitly retained as Unallocated per BRD business rule.
        loaded_rows.append({
            "REQ_NO": req_no,
            "RAISED_ON": raised.to_pydatetime(),
            "COMPLETED_ON": None if pd.isna(completed) else completed.to_pydatetime(),
            "CATEGORY": category,
            "SITE": site if site else "UNALLOCATED",
            "STATUS": status,
            "SOURCE": row["SOURCE"].upper(),
            "FLAT": row["FLAT"],
            "PRIORITY": row["PRIORITY"].upper(),
            "SOURCE_FILE": file_path.name,
            "LOAD_MONTH": file_path.stem.replace("AEFS_requests_", ""),
        })

    rows_loaded, rows_set_aside = len(loaded_rows), len(rejected_rows)
    if rows_read != rows_loaded + rows_set_aside:
        raise AssertionError(
            f"Row accounting failed: {rows_read} != {rows_loaded} + {rows_set_aside}"
        )

    db_path.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_PROCESSED.mkdir(parents=True, exist_ok=True)
    DEFAULT_LOGS.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path))
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS raw_requests (
                REQ_NO VARCHAR, RAISED_ON TIMESTAMP, COMPLETED_ON TIMESTAMP,
                CATEGORY VARCHAR, SITE VARCHAR, STATUS VARCHAR, SOURCE VARCHAR,
                FLAT VARCHAR, PRIORITY VARCHAR, SOURCE_FILE VARCHAR, LOAD_MONTH VARCHAR
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS rejected_requests (
                REJECT_ID VARCHAR, RUN_ID VARCHAR, REQ_NO VARCHAR, SOURCE_FILE VARCHAR,
                REASON_CODE VARCHAR, REASON_DESCRIPTION VARCHAR, RAW_RECORD VARCHAR,
                REJECTED_AT TIMESTAMP
            )
        """)
        # Upgrade databases created by the starter version without discarding rejects.
        reject_columns = {r[1] for r in con.execute("PRAGMA table_info('rejected_requests')").fetchall()}
        for column, sql_type in (("REJECT_ID", "VARCHAR"), ("REJECTED_AT", "TIMESTAMP")):
            if column not in reject_columns:
                con.execute(f"ALTER TABLE rejected_requests ADD COLUMN {column} {sql_type}")
        con.execute("UPDATE rejected_requests SET REJECT_ID = CAST(uuid() AS VARCHAR) WHERE REJECT_ID IS NULL")
        con.execute("UPDATE rejected_requests SET REJECTED_AT = CURRENT_TIMESTAMP WHERE REJECTED_AT IS NULL")
        con.execute("""
            CREATE TABLE IF NOT EXISTS load_run_log (
                RUN_ID VARCHAR, FILE_NAME VARCHAR, MONTH VARCHAR,
                ROWS_READ BIGINT, ROWS_LOADED BIGINT, ROWS_SET_ASIDE BIGINT,
                START_TIME TIMESTAMP, END_TIME TIMESTAMP, TIME_TAKEN_SECONDS DOUBLE,
                RUN_STATUS VARCHAR
            )
        """)

        # Re-loading this same source replaces its current data; the run history remains append-only.
        con.execute("BEGIN TRANSACTION")
        con.execute("DELETE FROM raw_requests WHERE SOURCE_FILE = ?", [file_path.name])
        con.execute("DELETE FROM rejected_requests WHERE SOURCE_FILE = ?", [file_path.name])

        loaded_df = pd.DataFrame(loaded_rows)
        if not loaded_df.empty:
            con.register("loaded_batch", loaded_df)
            con.execute("INSERT INTO raw_requests SELECT * FROM loaded_batch")
            con.unregister("loaded_batch")

        rejected_df = pd.DataFrame(rejected_rows, columns=[
            "REJECT_ID", "RUN_ID", "REQ_NO", "SOURCE_FILE", "REASON_CODE",
            "REASON_DESCRIPTION", "RAW_RECORD", "REJECTED_AT"
        ])
        if not rejected_df.empty:
            con.register("rejected_batch", rejected_df)
            con.execute("""
                INSERT INTO rejected_requests
                (REJECT_ID, RUN_ID, REQ_NO, SOURCE_FILE, REASON_CODE,
                 REASON_DESCRIPTION, RAW_RECORD, REJECTED_AT)
                SELECT REJECT_ID, RUN_ID, REQ_NO, SOURCE_FILE, REASON_CODE,
                       REASON_DESCRIPTION, RAW_RECORD, REJECTED_AT
                FROM rejected_batch
            """)
            con.unregister("rejected_batch")

        elapsed = time.perf_counter() - started
        start_time = started_at
        end_time = datetime.now(timezone.utc).replace(tzinfo=None)
        con.execute("""
            INSERT INTO load_run_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            run_id, file_path.name, file_path.stem.replace("AEFS_requests_", ""),
            rows_read, rows_loaded, rows_set_aside, start_time, end_time,
            elapsed, "SUCCESS"
        ])
        con.execute("COMMIT")

        parquet_path = DEFAULT_PROCESSED / f"{file_path.stem}.parquet"
        parquet_sql_path = str(parquet_path).replace("'", "''")
        safe_file_name = file_path.name.replace("'", "''")
        con.execute(
            f"COPY (SELECT * FROM raw_requests WHERE SOURCE_FILE = '{safe_file_name}') "
            f"TO '{parquet_sql_path}' (FORMAT PARQUET)"
        )

        # Export only operational counts/reasons; never names or mobile numbers.
        log_csv = DEFAULT_LOGS / "load_run_log.csv"
        log_sql_path = str(log_csv).replace("'", "''")
        con.execute(
            f"COPY (SELECT * FROM load_run_log ORDER BY START_TIME) "
            f"TO '{log_sql_path}' (HEADER, DELIMITER ',')"
        )
        quality_csv = DEFAULT_LOGS / f"{file_path.stem}_quality_by_reason.csv"
        quality_sql_path = str(quality_csv).replace("'", "''")
        con.execute(f"""
            COPY (
                SELECT REASON_CODE, REASON_DESCRIPTION, COUNT(*) AS ROW_COUNT
                FROM rejected_requests
                WHERE RUN_ID = '{run_id}'
                GROUP BY REASON_CODE, REASON_DESCRIPTION
                ORDER BY REASON_CODE
            ) TO '{quality_sql_path}' (HEADER, DELIMITER ',')
        """)

        actual_loaded = con.execute(
            "SELECT COUNT(*) FROM raw_requests WHERE SOURCE_FILE = ?", [file_path.name]
        ).fetchone()[0]
        actual_rejected = con.execute(
            "SELECT COUNT(*) FROM rejected_requests WHERE RUN_ID = ?", [run_id]
        ).fetchone()[0]
        if actual_loaded != rows_loaded or actual_rejected != rows_set_aside:
            raise AssertionError("DuckDB row counts do not match the run accounting.")
    except Exception:
        try:
            con.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        con.close()

    result = {
        "run_id": run_id, "file": file_path.name,
        "rows_read": rows_read, "rows_loaded": rows_loaded,
        "rows_set_aside": rows_set_aside,
        "accounting_check": rows_read == rows_loaded + rows_set_aside,
        "database": str(db_path), "parquet": str(parquet_path),
    }
    print(json.dumps(result, indent=2))
    return result

def main():
    parser = argparse.ArgumentParser(description="Load one AEFS monthly file into DuckDB.")
    parser.add_argument("--file", type=Path, required=True, help="Monthly CSV file to load.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="DuckDB database path.")
    parser.add_argument("--targets", type=Path, default=DEFAULT_RAW / "AEFS_requests_targets.csv")
    args = parser.parse_args()
    load_month(args.file, args.db, args.targets)

if __name__ == "__main__":
    main()
