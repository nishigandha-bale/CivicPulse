"""Small hand-calculated acceptance tests for measures.py."""

import pandas as pd
import pytest

from civicpulse.measures import (
    median_time_to_close_hours,
    open_backlog,
    p90_time_to_close_hours,
    request_volume,
    share_closed_within_allowed_time,
)


@pytest.fixture
def sample():
    # REQ-4 appears twice to prove volume/backlog count distinct requests.
    return pd.DataFrame(
        [
            {"REQ_NO": "REQ-1", "STATUS": "COMPLETED", "time_to_close_hours": 2,  "allowed_hours": 4},
            {"REQ_NO": "REQ-2", "STATUS": "completed", "time_to_close_hours": 4, "allowed_hours": 4},
            {"REQ_NO": "REQ-3", "STATUS": "COMPLETED", "time_to_close_hours": 8,  "allowed_hours": 6},
            {"REQ_NO": "REQ-4", "STATUS": "OPEN", "time_to_close_hours": None,   "allowed_hours": 8},
            {"REQ_NO": "REQ-4", "STATUS": "ON HOLD", "time_to_close_hours": None, "allowed_hours": 8},
        ]
    )


def test_request_volume_counts_distinct_requests(sample):
    assert request_volume(sample) == 4


def test_median_close_time_uses_completed_requests_only(sample):
    assert median_time_to_close_hours(sample) == 4.0


def test_p90_close_time_uses_linear_interpolation(sample):
    # p90 of [2, 4, 8] = 7.2 using linear interpolation.
    assert p90_time_to_close_hours(sample) == pytest.approx(7.2)


def test_open_backlog_counts_open_and_on_hold_once(sample):
    assert open_backlog(sample) == 1


def test_share_closed_within_allowed_time(sample):
    # REQ-1 and REQ-2 meet the allowance; REQ-3 does not.
    assert share_closed_within_allowed_time(sample) == pytest.approx(2 / 3)


def test_empty_completed_slice_returns_none():
    df = pd.DataFrame(
        [{"REQ_NO": "REQ-9", "STATUS": "OPEN",
          "time_to_close_hours": None, "allowed_hours": 4}]
    )
    assert median_time_to_close_hours(df) is None
    assert p90_time_to_close_hours(df) is None
    assert share_closed_within_allowed_time(df) is None
