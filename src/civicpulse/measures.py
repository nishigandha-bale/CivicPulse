"""
Central definitions for the five AEFS service measures.

Input contract
--------------
Pass a pandas DataFrame that has already been cleaned, deduplicated and filtered
to exclude TEST, amenity-booking and visitor-pass rows. The frame must contain:

* REQ_NO: stable request identifier (deduplicated across channels upstream).
* time_to_close_hours: non-negative elapsed hours for completed requests.
* allowed_hours: contract allowance in hours for that request's site/priority.
* STATUS or COMPLETED_ON: used to identify open requests.

For sites whose contract uses WORKING hours, the upstream preparation step must
calculate time_to_close_hours on the agreed working-hours calendar. The BRD
leaves the definition of working hours open (Open Point 2), so this module
deliberately does not invent a calendar.

All dashboard/report aggregations should call these functions rather than
reimplementing the calculations elsewhere.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd


def _require_columns(df: pd.DataFrame, columns: list[str]) -> None:
    missing = [column for column in columns if column not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")


def _valid_numeric(series: pd.Series) -> pd.Series:
    """Return numeric, finite, non-negative values; invalid values become NaN."""
    values = pd.to_numeric(series, errors="coerce")
    return values.where(values.ge(0) & values.notna())


def _completed_mask(df: pd.DataFrame) -> pd.Series:
    """Identify completed rows using STATUS when present, else COMPLETED_ON."""
    if "STATUS" in df.columns:
        return df["STATUS"].astype("string").str.strip().str.casefold().eq("completed")
    _require_columns(df, ["COMPLETED_ON"])
    return df["COMPLETED_ON"].notna()


def request_volume(df: pd.DataFrame, request_id_col: str = "REQ_NO") -> int:
    """Return the number of distinct requests in the supplied reporting slice."""
    _require_columns(df, [request_id_col])
    return int(df[request_id_col].dropna().nunique())


def median_time_to_close_hours(
    df: pd.DataFrame, duration_col: str = "time_to_close_hours"
) -> Optional[float]:
    """Return the median close duration in hours for completed requests.

    Invalid, missing, negative and non-completed durations are excluded.
    Returns None when the slice contains no valid completed durations.
    """
    _require_columns(df, [duration_col])
    completed = _completed_mask(df)
    durations = _valid_numeric(df.loc[completed, duration_col]).dropna()
    if durations.empty:
        return None
    return float(durations.median())


def p90_time_to_close_hours(
    df: pd.DataFrame, duration_col: str = "time_to_close_hours"
) -> Optional[float]:
    """Return the 90th percentile close duration in hours for completed requests.

    Uses pandas' linear percentile interpolation. Invalid, missing, negative
    and non-completed durations are excluded. Returns None when no valid
    completed durations exist.
    """
    _require_columns(df, [duration_col])
    completed = _completed_mask(df)
    durations = _valid_numeric(df.loc[completed, duration_col]).dropna()
    if durations.empty:
        return None
    return float(durations.quantile(0.90, interpolation="linear"))


def open_backlog(
    df: pd.DataFrame,
    request_id_col: str = "REQ_NO",
    status_col: str = "STATUS",
    completed_on_col: str = "COMPLETED_ON",
) -> int:
    """Return distinct requests still open in the supplied reporting slice.

    When STATUS is present, any non-blank status other than COMPLETED is open
    (including ON HOLD). Otherwise, a missing COMPLETED_ON marks an open row.
    """
    _require_columns(df, [request_id_col])
    if status_col in df.columns:
        status = df[status_col].astype("string").str.strip().str.casefold()
        is_open = status.notna() & status.ne("") & status.ne("completed")
    else:
        _require_columns(df, [completed_on_col])
        is_open = df[completed_on_col].isna()
    return int(df.loc[is_open, request_id_col].dropna().nunique())


def share_closed_within_allowed_time(
    df: pd.DataFrame,
    duration_col: str = "time_to_close_hours",
    allowance_col: str = "allowed_hours",
) -> Optional[float]:
    """Return the share (0.0–1.0) of valid completed requests closed on time.

    A completed request is eligible only when both its close duration and its
    contract allowance are present, numeric and non-negative. A request meets
    the allowance when duration <= allowance. Returns None when no eligible
    completed requests exist.

    For WORKING-basis contracts, duration_col must contain the agreed working-
    hours duration; for CLOCK-basis contracts it contains elapsed clock hours.
    """
    _require_columns(df, [duration_col, allowance_col])
    completed = _completed_mask(df)
    durations = _valid_numeric(df[duration_col])
    allowances = _valid_numeric(df[allowance_col])
    eligible = completed & durations.notna() & allowances.notna()
    if not eligible.any():
        return None
    return float((durations.loc[eligible] <= allowances.loc[eligible]).mean())
