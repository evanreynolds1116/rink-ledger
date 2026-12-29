"""When is a shift chart too far from the boxscore to trust? Real fixtures, no network."""

import copy
import json
from pathlib import Path

import pytest

from rink.chart_check import charted_ice_time, disagrees

FIXTURES = Path(__file__).parent / "fixtures"
CHART = json.loads((FIXTURES / "shifts_2026020510.json").read_bytes())
BOXSCORE = json.loads((FIXTURES / "boxscore_2026020510.json").read_bytes())


def shift(start: str, end: str, period: int = 1) -> dict:
    return {
        "typeCode": 517,
        "playerId": 7,
        "period": period,
        "startTime": start,
        "endTime": end,
    }


def test_a_real_chart_agrees():
    assert not disagrees(CHART, BOXSCORE)


def test_overlaps_and_repeats_count_once():
    rows = [
        shift("00:00", "00:40"),
        shift("00:00", "00:40"),
        shift("00:30", "00:50"),
        shift("00:10", "00:20"),
        shift("00:00", "00:30", period=2),
        {"typeCode": 505, "playerId": 7, "period": 1},  # a goal marker
    ]
    assert charted_ice_time({"data": rows}) == {7: 80}


@pytest.mark.parametrize("change", ["missing shift", "extra player"])
def test_a_damaged_chart_disagrees(change):
    chart = copy.deepcopy(CHART)
    row = next(r for r in chart["data"] if r["typeCode"] == 517 and r["duration"] > "00:30")
    if change == "missing shift":
        chart["data"].remove(row)
    else:
        chart["data"].append(row | {"playerId": 1})
    assert disagrees(chart, BOXSCORE)
