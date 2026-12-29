"""Play-by-play: every event in a game, including goal scoring credit."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from rink.endpoints import WEB, GamePayload

TABLE = "play_by_play"


class Payload(GamePayload):
    plays: list[Any] = Field(min_length=1)


def url(game_id: int) -> str:
    return f"{WEB}/gamecenter/{game_id}/play-by-play"
