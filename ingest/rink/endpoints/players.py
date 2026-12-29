"""Player bios: name, position, birth date and handedness."""

from __future__ import annotations

from pydantic import BaseModel

from rink.endpoints import WEB

TABLE = "players"


class Payload(BaseModel):
    playerId: int
    position: str

    def check(self, player_id: int) -> None:
        if self.playerId != player_id:
            raise ValueError(f"asked for player {player_id}, got {self.playerId}")


def url(player_id: int) -> str:
    return f"{WEB}/player/{player_id}/landing"
