"""Decide what to load, then load it. Rules: docs/adr/0002-raw-load-rules.md and 0008."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Callable, Sequence
from types import ModuleType
from typing import Any

from rink.client import ApiError, NhlClient
from rink.endpoints import (
    NoData,
    boxscore,
    play_by_play,
    players,
    rosters,
    schedule,
    shifts,
    standings,
)
from rink.loaders import Key, RawStore

REPULL_DAYS = 7
MAX_CONSECUTIVE_FAILURES = 5
GAME_ENDPOINTS = (play_by_play, boxscore, shifts)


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
        self._load_new_players()

    def load_date(self, date: dt.date) -> None:
        """Load a date's games, pull the 7 days before it again, and update rosters."""
        first_day = date - dt.timedelta(days=REPULL_DAYS)
        games = {
            game.id: day.date
            for start in (first_day, date)
            for day in self._schedule_or_abort(start).gameWeek
            for game in day.games
            if game.is_loadable and first_day <= day.date <= date
        }
        self._load_games(games, repull_from=first_day)
        # Rosters are always today's, so an old date must not store them.
        if date >= self._today - dt.timedelta(days=REPULL_DAYS):
            self._load_rosters(date)
        self._load_new_players()

    def _load_games(self, games: dict[int, dt.date], repull_from: dt.date) -> None:
        loaded = {e.TABLE: self._store.loaded_keys(e.TABLE) for e in GAME_ENDPOINTS}
        due = [
            (game_id, endpoint)
            for game_id, played_on in sorted(games.items())
            for endpoint in GAME_ENDPOINTS
            if played_on >= repull_from or game_id not in loaded[endpoint.TABLE]
        ]
        self._fetch_all(f"{len(games)} finished games", due)

    def _load_rosters(self, date: dt.date) -> None:
        table = self._fetch(standings, date)
        if table is None:
            return
        keys = sorted(rosters.key(t.teamAbbrev.default, t.seasonId) for t in table.standings)
        self._fetch_all(f"{len(keys)} rosters", [(key, rosters) for key in keys])

    def _load_new_players(self) -> None:
        new = sorted(self._store.known_player_ids() - self._store.loaded_keys(players.TABLE))
        self._fetch_all(f"{len(new)} new players", [(player_id, players) for player_id in new])

    def _fetch_all(self, what: str, due: Sequence[tuple[Key, ModuleType]]) -> None:
        self._report(f"{what}: {len(due)} requests to make")
        for done, (key, endpoint) in enumerate(due, start=1):
            self._fetch(endpoint, key)
            if done % 100 == 0 or done == len(due):
                self._report(f"  {done}/{len(due)} {dict(self.outcomes)}")

    def _schedule_or_abort(self, start: dt.date) -> schedule.Payload:
        """Without the schedule we don't know what to load, so failure is fatal."""
        week = self._fetch(schedule, start)
        if week is None:
            raise LoadAborted(f"could not load the schedule for {start}")
        return week

    def _fetch(self, endpoint: ModuleType, key: Key) -> Any | None:
        """Request, check, store and log one response. Returns None if nothing was stored."""
        table, url = endpoint.TABLE, endpoint.url(key)
        status = attempts = None
        try:
            response = self._client.get(url)
            status, attempts = response.status, response.attempts
            parsed = endpoint.Payload.model_validate_json(response.body)
            parsed.check(key)
        except NoData as exc:
            self._store.log(table, key, url, "empty", status, attempts, str(exc))
            self.outcomes["empty"] += 1
            self._failures_in_a_row = 0
            self._report(f"  empty: {exc}")
            return None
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
