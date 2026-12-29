"""Play-by-play: every event in a game, including goal scoring credit."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from rink.endpoints import WEB

TABLE = "play_by_play"


class Payload(BaseModel):
    id: int
    gameState: str
    plays: list[Any] = Field(min_length=1)


def url(game_id: int) -> str:
    return f"{WEB}/gamecenter/{game_id}/play-by-play"
