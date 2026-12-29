"""End-to-end loads against a fake API and an in-memory DuckDB. No network."""

import datetime as dt
import json
from pathlib import Path

import duckdb
import httpx
import pytest

from rink.client import NhlClient
from rink.loaders import RawStore
from rink.pipeline import LoadAborted, Loader

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = dt.date(2025, 12, 31)


class FakeApi:
    """Serves a small season: Oct 7 2025 to Jun 15 2026, one page per 7 days."""

    def __init__(self, games: dict[int, tuple[str, int, str]]):
        self.games = games  # id -> (date, gameType, gameState)
        self.overrides: dict[str, httpx.Response] = {}
        self.requests: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/v1/")
        self.requests.append(path)
        if path in self.overrides:
            return self.overrides[path]
        kind, key, *rest = path.split("/")
        if kind == "schedule":
            return httpx.Response(200, json=self.week(dt.date.fromisoformat(key)))
        section = {"plays": [{}]} if rest == ["play-by-play"] else {"playerByGameStats": {"a": 1}}
        return httpx.Response(200, json={"id": int(key), "gameState": "OFF", **section})

    def week(self, start: dt.date) -> dict:
        days = [(start + dt.timedelta(days=n)).isoformat() for n in range(7)]
        return {
            "regularSeasonStartDate": "2025-10-07",
            "playoffEndDate": "2026-06-15",
            "nextStartDate": (start + dt.timedelta(days=7)).isoformat(),
            "gameWeek": [
                {
                    "date": day,
                    "games": [
                        {"id": i, "season": 20252026, "gameType": kind, "gameState": state}
                        for i, (date, kind, state) in self.games.items()
                        if date == day
                    ],
                }
                for day in days
            ],
        }

    @property
    def game_requests(self) -> list[str]:
        return [r.removeprefix("gamecenter/") for r in self.requests if "gamecenter" in r]


@pytest.fixture
def con():
    with duckdb.connect(":memory:") as connection:
        yield connection


def loader(con, api, today=TODAY) -> Loader:
    api.requests.clear()
    http = httpx.Client(transport=httpx.MockTransport(api))
    client = NhlClient(http, min_interval=0, max_attempts=2, sleep=lambda _: None)
    return Loader(client, RawStore(con, "run"), today=today, report=lambda _: None)


def count(con, table: str) -> int:
    return con.execute(f"select count(*) from raw.{table}").fetchone()[0]


def test_season_loads_only_finished_regular_season_and_playoff_games(con):
    api = FakeApi(
        {
            1: ("2025-10-07", 2, "OFF"),
            2: ("2025-10-20", 3, "FINAL"),
            3: ("2025-10-20", 1, "OFF"),  # preseason
            4: ("2025-10-20", 4, "OFF"),  # All-Star
            5: ("2025-10-20", 2, "FUT"),  # canceled or not played yet
        }
    )
    loader(con, api).load_season("20252026")
    assert api.game_requests == ["1/play-by-play", "1/boxscore", "2/play-by-play", "2/boxscore"]
    assert count(con, "play_by_play") == count(con, "boxscore") == 2


def test_season_walk_stops_at_today(con):
    api = FakeApi({})
    loader(con, api, today=dt.date(2025, 10, 20)).load_season("20252026")
    # The January 1 call finds the season's dates; then one call per week.
    assert api.requests == [
        "schedule/2026-01-01",
        "schedule/2025-10-07",
        "schedule/2025-10-14",
    ]


def test_second_run_repulls_only_recent_games(con):
    api = FakeApi({1: ("2025-10-07", 2, "OFF"), 2: ("2025-12-24", 2, "OFF")})
    loader(con, api).load_season("20252026")
    second = loader(con, api)
    second.load_season("20252026")
    assert api.game_requests == ["2/play-by-play", "2/boxscore"]
    assert second.outcomes["inserted"] == 0
    assert count(con, "play_by_play") == 2


def test_backfill_repulls_everything(con):
    api = FakeApi({1: ("2025-10-07", 2, "OFF")})
    loader(con, api).load_season("20252026")
    loader(con, api).load_season("20252026", backfill=True)
    assert api.game_requests == ["1/play-by-play", "1/boxscore"]


def test_failed_endpoint_is_logged_and_retried_alone_next_run(con):
    api = FakeApi({1: ("2025-10-07", 2, "OFF"), 2: ("2025-10-08", 2, "OFF")})
    api.overrides["gamecenter/1/boxscore"] = httpx.Response(500)
    first = loader(con, api)
    first.load_season("20252026")
    assert first.outcomes["failed"] == 1
    assert con.execute(
        "select endpoint, entity_key, http_status, attempts from raw._load_log "
        "where outcome = 'failed'"
    ).fetchall() == [("boxscore", "1", 500, 2)]

    api.overrides.clear()
    loader(con, api).load_season("20252026")
    assert api.game_requests == ["1/boxscore"]


@pytest.mark.parametrize(
    "body",
    [
        {"id": 1, "gameState": "OFF", "plays": []},
        {"id": 1, "gameState": "LIVE", "plays": [{}]},
        {"id": 999, "gameState": "OFF", "plays": [{}]},
        {"id": 1, "gameState": "OFF"},
    ],
    ids=["no events", "still live", "wrong game", "missing section"],
)
def test_bad_payloads_are_never_stored_as_loaded(con, body):
    api = FakeApi({1: ("2025-10-07", 2, "OFF")})
    api.overrides["gamecenter/1/play-by-play"] = httpx.Response(200, json=body)
    run = loader(con, api)
    run.load_season("20252026")
    assert run.outcomes["failed"] == 1
    assert count(con, "play_by_play") == 0


def test_stops_after_repeated_failures(con):
    api = FakeApi({i: ("2025-10-07", 2, "OFF") for i in range(1, 20)})
    for i in range(1, 20):
        for endpoint in ("play-by-play", "boxscore"):
            api.overrides[f"gamecenter/{i}/{endpoint}"] = httpx.Response(404)
    with pytest.raises(LoadAborted, match="5 failures in a row"):
        loader(con, api).load_season("20252026")
    assert len(api.game_requests) == 5


def test_unknown_season_is_refused(con):
    with pytest.raises(LoadAborted, match="no schedule for season 19992000"):
        loader(con, FakeApi({})).load_season("19992000")


def test_date_covers_the_day_and_the_seven_before_it(con):
    api = FakeApi(
        {
            1: ("2025-12-20", 2, "OFF"),
            2: ("2025-12-21", 2, "OFF"),
            3: ("2025-12-28", 2, "OFF"),
            4: ("2025-12-29", 2, "OFF"),
        }
    )
    loader(con, api).load_date(dt.date(2025, 12, 28))
    assert api.game_requests == ["2/play-by-play", "2/boxscore", "3/play-by-play", "3/boxscore"]
    loader(con, api).load_date(dt.date(2025, 12, 28))
    assert len(api.game_requests) == 4


def test_scoring_change_creates_a_second_version(con):
    """The real play-by-play fixture, with one goal re-credited after the game."""
    body = (FIXTURES / "play_by_play_2026020510.json").read_bytes()
    game = 2026020510
    api = FakeApi({game: ("2025-12-28", 2, "OFF")})
    path = f"gamecenter/{game}/play-by-play"
    api.overrides[path] = httpx.Response(200, content=body)
    loader(con, api).load_date(dt.date(2025, 12, 28))

    corrected = json.loads(body)
    goal = next(p for p in corrected["plays"] if p["typeDescKey"] == "goal")
    goal["details"]["scoringPlayerId"] = 8475765
    api.overrides[path] = httpx.Response(200, json=corrected)
    loader(con, api).load_date(dt.date(2025, 12, 28))
    assert count(con, "play_by_play") == 2
