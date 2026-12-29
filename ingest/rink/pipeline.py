"""Decide what to load, then load it. Rules: docs/adr/0002-raw-load-rules.md."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Callable

from pydantic import BaseModel

from rink.client import ApiError, NhlClient
from rink.endpoints import FINISHED_STATES, boxscore, play_by_play, schedule
from rink.loaders import Key, RawStore

REPULL_DAYS = 7
MAX_CONSECUTIVE_FAILURES = 5
GAME_ENDPOINTS = (play_by_play, boxscore)


class LoadAborted(Exception):
    """The load cannot sensibly continue."""


class Loader:
    def __init__(
        self,
        client: NhlClient,
        store: RawStore,
        today: dt.date,
        report: Callable[[str], None] = print,
    ):
        self._client = client
        self._store = store
        self._today = today
        self._report = report
        self._failures_in_a_row = 0
        self.outcomes: Counter[str] = Counter()

    def load_season(self, season: str, backfill: bool = False) -> None:
        """Load every finished game of a season, skipping ones already loaded."""
        # January 1 is always mid-season, and any in-season response says when
        # that season starts and ends.
        anchor = self._schedule_or_abort(dt.date(int(season[4:]), 1, 1))
        if anchor.regularSeasonStartDate.year != int(season[:4]):
            raise LoadAborted(f"the API has no schedule for season {season}")

        games: dict[int, dt.date] = {}
        start: dt.date | None = anchor.regularSeasonStartDate
        last_day = min(anchor.playoffEndDate, self._today)
        while start and start <= last_day:
            week = self._schedule_or_abort(start)
            games |= {
                game.id: day.date
                for day in week.gameWeek
                for game in day.games
                if game.is_loadable and game.season == int(season)
            }
            following = week.nextStartDate
            start = following if following and following > start else None

        repull_from = self._today - dt.timedelta(days=REPULL_DAYS)
        self._load_games(games, repull_from=dt.date.min if backfill else repull_from)

    def load_date(self, date: dt.date) -> None:
        """Load a date's games and pull the 7 days before it again."""
        first_day = date - dt.timedelta(days=REPULL_DAYS)
        games = {
            game.id: day.date
            for start in (first_day, date)
            for day in self._schedule_or_abort(start).gameWeek
            for game in day.games
            if game.is_loadable and first_day <= day.date <= date
        }
        self._load_games(games, repull_from=first_day)

    def _load_games(self, games: dict[int, dt.date], repull_from: dt.date) -> None:
        loaded = {e.TABLE: self._store.loaded_keys(e.TABLE) for e in GAME_ENDPOINTS}
        due = [
            (game_id, endpoint)
            for game_id, played_on in sorted(games.items())
            for endpoint in GAME_ENDPOINTS
            if played_on >= repull_from or game_id not in loaded[endpoint.TABLE]
        ]
        self._report(f"{len(games)} finished games in range, {len(due)} requests to make")
        for done, (game_id, endpoint) in enumerate(due, start=1):
            self._fetch(endpoint.TABLE, game_id, endpoint.url(game_id), endpoint.Payload)
            if done % 100 == 0 or done == len(due):
                self._report(f"  {done}/{len(due)} {dict(self.outcomes)}")

    def _schedule_or_abort(self, start: dt.date) -> schedule.Schedule:
        """Without the schedule we don't know what to load, so failure is fatal."""
        week = self._fetch("schedule", start, schedule.url(start), schedule.Schedule)
        if week is None:
            raise LoadAborted(f"could not load the schedule for {start}")
        return week

    def _fetch[T: BaseModel](self, table: str, key: Key, url: str, model: type[T]) -> T | None:
        """Request, check, store and log one response. Returns None on failure."""
        status = attempts = None
        try:
            response = self._client.get(url)
            status, attempts = response.status, response.attempts
            parsed = model.model_validate_json(response.body)
            if table != "schedule":
                check_game(parsed, key)
        except (ApiError, ValueError) as exc:  # pydantic's ValidationError is a ValueError
            if isinstance(exc, ApiError):
                status, attempts = exc.status, exc.attempts
            self._store.log(table, key, url, "failed", status, attempts, str(exc)[:1000])
            self.outcomes["failed"] += 1
            self._failures_in_a_row += 1
            self._report(f"  failed: {table} {key}: {str(exc).splitlines()[0]}")
            if self._failures_in_a_row >= MAX_CONSECUTIVE_FAILURES:
                raise LoadAborted(f"{MAX_CONSECUTIVE_FAILURES} failures in a row") from exc
            return None

        outcome = self._store.save(table, key, url, response.body)
        self._store.log(table, key, url, outcome, status, attempts)
        self.outcomes[outcome] += 1
        self._failures_in_a_row = 0
        return parsed


def check_game(payload: BaseModel, game_id: Key) -> None:
    """Reject a response that is for another game, or for one still in progress."""
    if payload.id != game_id:
        raise ValueError(f"asked for game {game_id}, got {payload.id}")
    if payload.gameState not in FINISHED_STATES:
        raise ValueError(f"game {game_id} is not finished: gameState {payload.gameState}")
