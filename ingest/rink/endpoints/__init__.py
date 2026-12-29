"""One module per NHL API endpoint: its URL, and the few fields the loader reads.

The models here check a response and steer the load. They never reshape what is
stored: raw tables keep the body exactly as received. `check` rejects a response
that parses but is not what was asked for. The one exception is `shift_reports`, which
is a web page and is turned into JSON first (ADR 0012).
"""

from pydantic import BaseModel

WEB = "https://api-web.nhle.com/v1"

# ADR 0001: a game counts as finished in either state.
FINISHED_STATES = {"FINAL", "OFF"}


class NoData(Exception):
    """A valid response with nothing in it yet. Not a failure, but nothing to store."""


class GamePayload(BaseModel):
    id: int
    gameState: str

    def check(self, game_id: int) -> None:
        """Reject a response for another game, or for one still in progress."""
        if self.id != game_id:
            raise ValueError(f"asked for game {game_id}, got {self.id}")
        if self.gameState not in FINISHED_STATES:
            raise ValueError(f"game {game_id} is not finished: gameState {self.gameState}")
