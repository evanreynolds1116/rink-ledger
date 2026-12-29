"""Schedule: one call returns the 7 days starting at the requested date."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel

from rink.endpoints import FINISHED_STATES, WEB

# ADR 0002: regular season and playoffs only.
LOADED_GAME_TYPES = {2, 3}

TABLE = "schedule"


class Game(BaseModel):
    id: int
    season: int
    gameType: int
    gameState: str

    @property
    def is_loadable(self) -> bool:
        return self.gameType in LOADED_GAME_TYPES and self.gameState in FINISHED_STATES


class Day(BaseModel):
    date: dt.date
    games: list[Game]


class Payload(BaseModel):
    gameWeek: list[Day]
    regularSeasonStartDate: dt.date
    playoffEndDate: dt.date
    nextStartDate: dt.date | None = None

    def check(self, start: dt.date) -> None:
        """Any week will do: out of season the API may answer with a later one."""


def url(date: dt.date) -> str:
    return f"{WEB}/schedule/{date.isoformat()}"
