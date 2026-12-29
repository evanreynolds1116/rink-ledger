"""A team's roster as it is today. Past seasons are not a history (ADR 0008)."""

from __future__ import annotations

from pydantic import BaseModel

from rink.endpoints import WEB, NoData

TABLE = "rosters"


class Player(BaseModel):
    id: int


class Payload(BaseModel):
    forwards: list[Player]
    defensemen: list[Player]
    goalies: list[Player]

    def check(self, key: str) -> None:
        if not (self.forwards or self.defensemen or self.goalies):
            raise NoData(f"empty roster for {key}")


def key(team: str, season: int) -> str:
    """The response names neither the team nor the season, so the key has to."""
    return f"{team}-{season}"


def url(roster_key: str) -> str:
    team, season = roster_key.split("-")
    return f"{WEB}/roster/{team}/{season}"
