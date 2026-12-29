"""Standings on a date. Also tells the loader which teams have a roster to pull."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel

from rink.endpoints import WEB, NoData

TABLE = "standings"


class Name(BaseModel):
    default: str


class Team(BaseModel):
    teamAbbrev: Name
    seasonId: int


class Payload(BaseModel):
    standings: list[Team]

    def check(self, date: dt.date) -> None:
        if not self.standings:
            raise NoData(f"no standings on {date}, so it is out of season")


def url(date: dt.date) -> str:
    return f"{WEB}/standings/{date.isoformat()}"
