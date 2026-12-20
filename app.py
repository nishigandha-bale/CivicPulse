from __future__ import annotations

from pathlib import Path
import streamlit as st
import pandas as pd
import duckdb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "civicpulse.duckdb"
PARQUET_DIR = ROOT / "processed"

st.set_page_config(
    page_title="CivicPulse | Service Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_data(show_spinner="Loading service request data…")
def load_data() -> pd.DataFrame:
    """Load only analytics-safe columns; resident names/mobile are never queried."""
    if DB_PATH.exists():
        con = duckdb.connect(str(DB_PATH), read_only=True)
        try:
            tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
            if "raw_requests" in tables:
                frame = con.execute("""
                    SELECT REQ_NO, RAISED_ON, COMPLETED_ON, CATEGORY, SITE, STATUS,
                           SOURCE, FLAT, PRIORITY, LOAD_MONTH
                    FROM raw_requests
                """).df()
            else:
                frame = pd.DataFrame()
        finally:
            con.close()
        if not frame.empty:
            return frame

    parquet_files = sorted(PARQUET_DIR.glob("AEFS_requests_*.parquet"))
    if parquet_files:
        con = duckdb.connect()
        try:
            files = [str(p).replace("'", "''") for p in parquet_files]
            union_sql = " UNION ALL ".join(
                f"SELECT * FROM read_parquet('{p}')" for p in files
            )
            return con.execute(union_sql).df()
        finally:
            con.close()
    return pd.DataFrame()

def normalise(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame
    data = frame.copy()
    data["RAISED_ON"] = pd.to_datetime(data["RAISED_ON"], errors="coerce")
    data["COMPLETED_ON"] = pd.to_datetime(data["COMPLETED_ON"], errors="coerce")
    for col in ["CATEGORY", "SITE", "STATUS"]:
        data[col] = data[col].fillna("").astype(str).str.strip().str.upper()
    data["SITE"] = data["SITE"].replace("", "UNALLOCATED")
    data["STATUS"] = data["STATUS"].replace({"COMPLETE": "COMPLETED"})
    data = data.dropna(subset=["RAISED_ON"])
    data = data.drop_duplicates(subset=["REQ_NO"], keep="first")
    return data

st.title("CivicPulse — Service Analytics Dashboard")
st.caption("Aravali Estates Facility Services Private Limited | Reporting period: Nov 2025 – Oct 2026")
st.markdown(
    "Explore service-request volumes and daily movement by date, category and site. "
    "Resident names and mobile numbers are not displayed."
)

data = normalise(load_data())
if data.empty:
    st.error("No analytics data found. Place the prepared DuckDB database or processed Parquet files in the project data folder.")
    st.stop()

min_date = data["RAISED_ON"].min().date()
max_date = data["RAISED_ON"].max().date()

with st.sidebar:
    st.header("Filters")
    date_range = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        help="Filter by the date the service request was raised.",
    )
    categories = sorted(x for x in data["CATEGORY"].dropna().unique() if x)
    selected_categories = st.multiselect("Category", categories, default=categories)
    sites = sorted(x for x in data["SITE"].dropna().unique() if x)
    selected_sites = st.multiselect("Area / Site", sites, default=sites)
    st.divider()
    st.caption("Filters update all metrics, tables and trends.")

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range

filtered = data[
    data["RAISED_ON"].dt.date.between(start_date, end_date)
    & data["CATEGORY"].isin(selected_categories)
    & data["SITE"].isin(selected_sites)
].copy()

if filtered.empty:
    st.warning("No requests match the selected filters. Adjust the date, category or area filters.")
    st.stop()

filtered["IS_COMPLETED"] = (
    filtered["STATUS"].eq("COMPLETED") | filtered["COMPLETED_ON"].notna()
)
filtered["IS_OPEN"] = ~filtered["IS_COMPLETED"]
filtered["RAISED_DATE"] = filtered["RAISED_ON"].dt.date
filtered["CLOSED_DATE"] = filtered["COMPLETED_ON"].dt.date

total = filtered["REQ_NO"].nunique()
completed = filtered.loc[filtered["IS_COMPLETED"], "REQ_NO"].nunique()
open_count = filtered.loc[filtered["IS_OPEN"], "REQ_NO"].nunique()
on_hold = filtered.loc[filtered["STATUS"].eq("ON HOLD"), "REQ_NO"].nunique()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Requests raised", f"{total:,}")
m2.metric("Completed", f"{completed:,}")
m3.metric("Currently open", f"{open_count:,}")
m4.metric("On hold", f"{on_hold:,}")

st.divider()
left, right = st.columns([1.1, 1])

with left:
    st.subheader("Ranked site table")
    ranked = (
        filtered.groupby("SITE", dropna=False)
        .agg(
            Requests=("REQ_NO", "nunique"),
            Completed=("IS_COMPLETED", "sum"),
            Open=("IS_OPEN", "sum"),
        )
        .reset_index()
        .sort_values(["Requests", "SITE"], ascending=[False, True])
        .reset_index(drop=True)
    )
    ranked.insert(0, "Rank", range(1, len(ranked) + 1))
    st.dataframe(
        ranked,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Requests": st.column_config.NumberColumn(format="%d"),
            "Completed": st.column_config.NumberColumn(format="%d"),
            "Open": st.column_config.NumberColumn(format="%d"),
        },
    )
    st.caption("Ranking is by distinct requests raised in the selected period.")

with right:
    st.subheader("Requests by category")
    category_summary = (
        filtered.groupby("CATEGORY")["REQ_NO"].nunique()
        .sort_values(ascending=False)
        .rename("Requests")
    )
    st.bar_chart(category_summary, height=310)

st.divider()
st.subheader("Daily request trend")
daily_raised = filtered.groupby("RAISED_DATE")["REQ_NO"].nunique().rename("Raised")
daily_closed = (
    filtered.dropna(subset=["CLOSED_DATE"])
    .groupby("CLOSED_DATE")["REQ_NO"].nunique()
    .rename("Completed")
)
daily = pd.concat([daily_raised, daily_closed], axis=1).fillna(0).sort_index()
daily.index = pd.to_datetime(daily.index)
st.line_chart(daily[["Raised", "Completed"]], height=300)

st.subheader("Backlog trend")
# Daily open backlog is estimated from the selected slice's raised and completed events.
# The supplied source contains current status, not historical status snapshots.
backlog = pd.DataFrame(index=daily.index)
backlog["Raised"] = daily["Raised"]
backlog["Completed"] = daily["Completed"]
backlog["Estimated open balance"] = (daily["Raised"] - daily["Completed"]).cumsum().clip(lower=0)
st.area_chart(backlog[["Estimated open balance"]], height=260)
st.caption(
    "Backlog trend is an event-based estimate for the filtered cohort, not a historical "
    "end-of-day snapshot. The source export contains current status only."
)

with st.expander("About this dashboard and data limitations"):
    st.markdown(
        """
        - Requests are deduplicated by request number for dashboard counts.
        - Requests are assigned to the date on which they were raised.
        - `UNALLOCATED` is retained as an area when the source site is blank.
        - The ranked table ranks sites by request volume; it does not imply SLA or penalty performance.
        - Historical time-on-hold and true historical daily backlog cannot be reconstructed from the current-status export alone.
        - Contract working-hour definitions and category-to-priority mapping remain client open points in the BRD.
        """
    )
st.caption("CivicPulse Release 1.0 • Internal project dashboard")
