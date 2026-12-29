"""Boxscore: final score and per-player game stats."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from rink.endpoints import WEB

TABLE = "boxscore"


class Payload(BaseModel):
    id: int
    gameState: str
    playerByGameStats: dict[str, Any] = Field(min_length=1)


def url(game_id: int) -> str:
    return f"{WEB}/gamecenter/{game_id}/boxscore"
