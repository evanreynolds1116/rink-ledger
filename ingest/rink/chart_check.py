"""Compare a shift chart with the boxscore, to find charts that cannot be trusted.

The API's charts are usually right to the second. A few have missing or extra shifts,
and one held another game's players. See docs/adr/0012-shift-reports.md.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

SHIFT = 517  # typeCode; the chart also has goal markers (ADR 0001)
MAX_SECONDS_OFF = 5


def _seconds(clock: str) -> int:
    minutes, seconds = clock.split(":")
    return int(minutes) * 60 + int(seconds)


def charted_ice_time(chart: dict[str, Any]) -> dict[int, int]:
    """Seconds on the ice per player. Overlapping shifts count once (ADR 0009)."""
    shifts = defaultdict(list)
    for row in chart["data"]:
        if row.get("typeCode") == SHIFT:
            shifts[row["playerId"], row["period"]].append(
                (_seconds(row["startTime"]), _seconds(row["endTime"]))
            )
    total: dict[int, int] = defaultdict(int)
    for (player_id, _), spans in shifts.items():
        covered_until = 0
        for start, end in sorted(spans):
            total[player_id] += max(0, end - max(start, covered_until))
            covered_until = max(covered_until, end)
    return dict(total)


def official_ice_time(boxscore: dict[str, Any]) -> dict[int, int]:
    return {
        player["playerId"]: _seconds(player["toi"])
        for team in boxscore["playerByGameStats"].values()
        for group in team.values()
        for player in group
        if "toi" in player
    }


def disagrees(chart: dict[str, Any], boxscore: dict[str, Any]) -> bool:
    """Whether anyone's ice time is off, or someone in the chart did not dress."""
    charted, official = charted_ice_time(chart), official_ice_time(boxscore)
    if charted.keys() - official.keys():
        return True
    return any(
        abs(seconds - charted.get(player_id, 0)) > MAX_SECONDS_OFF
        for player_id, seconds in official.items()
    )
