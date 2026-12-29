"""Shift charts: who was on the ice when. A different host from the other endpoints."""

from __future__ import annotations

from pydantic import BaseModel

from rink.endpoints import NoData

TABLE = "shifts"


class Row(BaseModel):
    gameId: int


class Payload(BaseModel):
    data: list[Row]
    total: int

    def check(self, game_id: int) -> None:
        if len(self.data) != self.total:
            raise ValueError(f"got {len(self.data)} of {self.total} shift rows")
        # Some finished games have no shift chart (ADR 0008).
        if not self.data:
            raise NoData(f"no shifts for game {game_id}")
        if {row.gameId for row in self.data} != {game_id}:
            raise ValueError(f"asked for shifts of game {game_id}, got other games")


def url(game_id: int) -> str:
    return f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={game_id}"
