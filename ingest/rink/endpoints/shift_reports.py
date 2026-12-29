"""Shift reports: the league's web page of each team's shifts in a game.

Only used when the API's shift chart is missing or wrong (ADR 0012). There is one page per team, so
a key names a game and a side, such as `2026020154-home`. Unlike the other endpoints
this is HTML, so `to_json` picks the shifts out of the page before it is stored.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser

from pydantic import BaseModel, Field

from rink.endpoints import NoData

TABLE = "shift_reports"
# The site answers 404 when a game has no report. That is not a failure.
MISSING_IS_EMPTY = True

SIDES = {"home": "TH", "away": "TV"}  # as in the page's file name
PLAYER = re.compile(r"(\d+) (.+)")  # 15 SISSONS, COLTON
CLOCK = re.compile(r"(\d+:\d\d) / \d+:\d\d")  # elapsed / game clock


class Shift(BaseModel):
    sweaterNumber: int
    playerName: str
    shiftNumber: int
    period: str = Field(pattern=r"^(\d+|OT)$")
    startTime: str
    endTime: str


class Payload(BaseModel):
    gameNumber: str
    state: str
    shifts: list[Shift]

    def check(self, report_key: str) -> None:
        if self.gameNumber != report_key[6:10]:
            raise ValueError(f"asked for report {report_key}, got game {self.gameNumber}")
        if self.state != "Final":
            raise ValueError(f"report {report_key} is not final: {self.state}")
        if not self.shifts:
            raise NoData(f"no shifts in report {report_key}")


def key(game_id: int, side: str) -> str:
    return f"{game_id}-{side}"


def url(report_key: str) -> str:
    game_id, side = report_key.split("-")
    first_year = int(game_id[:4])
    season = f"{first_year}{first_year + 1}"
    return f"https://www.nhl.com/scores/htmlreports/{season}/{SIDES[side]}{game_id[4:]}.HTM"


class _TableRows(HTMLParser):
    """Collects the text of each table row's cells."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] = []
        self._cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag == "td":
            self._cell = []

    def handle_data(self, data: str) -> None:
        self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td":
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = []
        elif tag == "tr":
            self.rows.append(self._row)
            self._row = []  # tables are nested, so an outer cell may still close


def to_json(body: bytes) -> bytes:
    page = _TableRows()
    page.feed(body.decode("utf-8"))

    game_number = state = ""
    player: re.Match[str] | None = None
    shifts = []
    for row in page.rows:
        match row:
            case [cell] if found := PLAYER.fullmatch(cell):
                player = found
            case [cell] if cell.startswith("Game ") and cell[5:].isdigit():
                game_number = cell[5:]
            case ["Final"]:
                state = "Final"
            # Totals per period follow each player's shifts. They have no clock times.
            case [number, period, start, end, duration, event] if (
                player and (began := CLOCK.fullmatch(start)) and (ended := CLOCK.fullmatch(end))
            ):
                shifts.append(
                    {
                        "sweaterNumber": int(player[1]),
                        "playerName": player[2],
                        "shiftNumber": int(number),
                        "period": period,
                        "startTime": began[1],
                        "endTime": ended[1],
                        "duration": duration,
                        "event": event,
                    }
                )
    return json.dumps({"gameNumber": game_number, "state": state, "shifts": shifts}).encode()
