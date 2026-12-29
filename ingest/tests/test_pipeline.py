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
GAP = 2025020001  # a game the API may have no shift chart for


def report_page(game_number: str) -> str:
    cells = ["1", "1", "0:00 / 20:00", "0:30 / 19:30", "00:30", ""]
    return (
        f"<table><tr><td>Game {game_number}</td></tr><tr><td>Final</td></tr>"
        "<tr><td>9 PLAYER, SOME</td></tr>"
        f"<tr>{''.join(f'<td>{cell}</td>' for cell in cells)}</tr></table>"
    )


class FakeApi:
    """Serves a small season: Oct 7 2025 to Jun 15 2026, one page per 7 days."""

    def __init__(self, games: dict[int, tuple[str, int, str]]):
        self.games = games  # id -> (date, gameType, gameState)
        self.overrides: dict[str, httpx.Response] = {}
        self.requests: list[str] = []
        self.lineup = [10]  # everyone who played, in every game
        self.rosters = {"DET": [10], "TOR": [20]}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/v1/")
        if path.endswith("/shiftcharts"):
            path = f"shifts/{request.url.params['cayenneExp'].removeprefix('gameId=')}"
        if "/htmlreports/" in path:  # .../TH020001.HTM -> report/TH020001
            path = f"report/{Path(path).stem}"
        self.requests.append(path)
        if path in self.overrides:
            return self.overrides[path]
        kind, key, *rest = path.split("/")
        if kind == "schedule":
            return httpx.Response(200, json=self.week(dt.date.fromisoformat(key)))
        if kind == "report":
            return httpx.Response(200, text=report_page(key[-4:]))
        return httpx.Response(200, json=self.body(kind, key, rest))

    def body(self, kind: str, key: str, rest: list[str]) -> dict:
        match kind:
            case "shifts":
                return {"data": [{"gameId": int(key)}], "total": 1}
            case "standings":
                teams = [{"teamAbbrev": {"default": t}, "seasonId": 20252026} for t in self.rosters]
                return {"standings": teams}
            case "roster":
                players = [{"id": i} for i in self.rosters[key]]
                return {"forwards": players, "defensemen": [], "goalies": []}
            case "player":
                return {"playerId": int(key), "position": "C"}
        game = {"id": int(key), "gameState": "OFF"}
        if rest == ["play-by-play"]:
            return game | {"plays": [{}]}
        skaters = [{"playerId": i} for i in self.lineup]
        return game | {"playerByGameStats": {"homeTeam": {"forwards": skaters}}}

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
        """Play-by-play and boxscore requests, such as `1/boxscore`."""
        return [r.removeprefix("gamecenter/") for r in self.requests if "gamecenter" in r]

    def requested(self, kind: str) -> list[str]:
        """Keys requested from one other endpoint, such as `shifts`."""
        return [r.removeprefix(f"{kind}/") for r in self.requests if r.startswith(f"{kind}/")]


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
    assert api.requested("shifts") == ["1", "2"]
    assert count(con, "play_by_play") == count(con, "boxscore") == count(con, "shifts") == 2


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
        api.overrides[f"shifts/{i}"] = httpx.Response(404)
        for endpoint in ("play-by-play", "boxscore"):
            api.overrides[f"gamecenter/{i}/{endpoint}"] = httpx.Response(404)
    with pytest.raises(LoadAborted, match="5 failures in a row"):
        loader(con, api).load_season("20252026")
    assert len(api.game_requests) + len(api.requested("shifts")) == 5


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


def no_shifts() -> httpx.Response:
    return httpx.Response(200, json={"data": [], "total": 0})


def test_empty_shift_chart_is_not_a_failure_and_is_asked_for_again(con):
    api = FakeApi({GAP: ("2025-10-07", 2, "OFF")})
    api.overrides[f"shifts/{GAP}"] = no_shifts()
    first = loader(con, api)
    first.load_season("20252026")
    assert first.outcomes["empty"] == 1
    assert first.outcomes["failed"] == 0
    assert count(con, "shifts") == 0

    api.overrides.clear()
    loader(con, api).load_season("20252026")
    assert api.game_requests == []
    assert api.requested("shifts") == [str(GAP)]
    assert count(con, "shifts") == 1


def test_reports_are_loaded_only_for_games_without_a_shift_chart(con):
    api = FakeApi({GAP: ("2025-10-07", 2, "OFF"), GAP + 1: ("2025-10-08", 2, "OFF")})
    api.overrides[f"shifts/{GAP}"] = no_shifts()
    loader(con, api).load_season("20252026")
    assert api.requested("report") == ["TH020001", "TV020001"]
    [(payload,)] = con.execute(
        "select payload from raw.shift_reports where report_key = ?", [f"{GAP}-home"]
    ).fetchall()
    [shift] = json.loads(payload)["shifts"]
    assert (shift["sweaterNumber"], shift["startTime"], shift["endTime"]) == (9, "0:00", "0:30")

    # The API is asked again, but the reports are not.
    loader(con, api).load_season("20252026")
    assert api.requested("shifts") == [str(GAP)]
    assert api.requested("report") == []


def test_reports_are_loaded_when_a_chart_disagrees_with_the_boxscore(con):
    def chart(game_id: int, end: str) -> httpx.Response:
        shift = {"gameId": game_id, "typeCode": 517, "playerId": 10, "period": 1}
        shift |= {"startTime": "00:00", "endTime": end}
        return httpx.Response(200, json={"data": [shift], "total": 1})

    api = FakeApi({GAP: ("2025-10-07", 2, "OFF"), GAP + 1: ("2025-10-08", 2, "OFF")})
    players = {"homeTeam": {"forwards": [{"playerId": 10, "toi": "00:40"}]}}
    for game_id, end in ((GAP, "00:40"), (GAP + 1, "00:20")):
        body = {"id": game_id, "gameState": "OFF", "playerByGameStats": players}
        api.overrides[f"gamecenter/{game_id}/boxscore"] = httpx.Response(200, json=body)
        api.overrides[f"shifts/{game_id}"] = chart(game_id, end)
    loader(con, api).load_season("20252026")
    assert api.requested("report") == ["TH020002", "TV020002"]


def test_missing_reports_are_empty_not_failed_and_never_stop_a_load(con):
    games = range(GAP, GAP + 10)
    api = FakeApi({i: ("2025-10-07", 2, "OFF") for i in games})
    api.overrides = {f"shifts/{i}": no_shifts() for i in games}
    api.overrides |= {
        f"report/{prefix}{str(i)[4:]}": httpx.Response(404)
        for i in games
        for prefix in ("TH", "TV")
    }
    run = loader(con, api)
    run.load_season("20252026")
    assert run.outcomes["empty"] == 30
    assert run.outcomes["failed"] == 0
    assert count(con, "shift_reports") == 0


def test_a_changed_report_page_is_never_stored(con):
    api = FakeApi({GAP: ("2025-10-07", 2, "OFF")})
    api.overrides[f"shifts/{GAP}"] = no_shifts()
    api.overrides["report/TH020001"] = httpx.Response(200, text="<p>New design</p>")
    run = loader(con, api)
    run.load_season("20252026")
    assert run.outcomes["failed"] == 1
    assert count(con, "shift_reports") == 1  # the away page


def test_empty_shift_charts_never_stop_a_load(con):
    games = range(GAP, GAP + 10)
    api = FakeApi({i: ("2025-10-07", 2, "OFF") for i in games})
    api.overrides = {f"shifts/{i}": no_shifts() for i in games}
    run = loader(con, api)
    run.load_season("20252026")
    assert run.outcomes["empty"] == 10
    assert count(con, "boxscore") == 10


@pytest.mark.parametrize(
    "body",
    [{"data": [{"gameId": 1}], "total": 2}, {"data": [{"gameId": 9}], "total": 1}],
    ids=["cut off", "wrong game"],
)
def test_bad_shift_charts_are_never_stored(con, body):
    api = FakeApi({1: ("2025-10-07", 2, "OFF")})
    api.overrides["shifts/1"] = httpx.Response(200, json=body)
    run = loader(con, api)
    run.load_season("20252026")
    assert run.outcomes["failed"] == 1
    assert count(con, "shifts") == 0


def test_players_are_pulled_once_from_boxscores_and_rosters(con):
    api = FakeApi({1: ("2025-12-28", 2, "OFF")})
    loader(con, api).load_date(dt.date(2025, 12, 28))
    assert api.requested("player") == ["10/landing", "20/landing"]  # 20 has not played

    api.rosters["TOR"] = [20, 30]
    loader(con, api).load_date(dt.date(2025, 12, 28))
    assert api.requested("player") == ["30/landing"]
    assert count(con, "players") == 3


def test_roster_move_creates_a_second_version(con):
    api = FakeApi({})
    loader(con, api).load_date(dt.date(2025, 12, 30))
    api.rosters = {"DET": [], "TOR": [20, 10]}
    run = loader(con, api)
    run.load_date(dt.date(2025, 12, 30))
    keys = con.execute("select roster_key from raw.rosters order by _loaded_at").fetchall()
    assert keys == [("DET-20252026",), ("TOR-20252026",), ("TOR-20252026",)]
    assert run.outcomes["empty"] == 1


def test_old_dates_and_seasons_do_not_pull_rosters(con):
    api = FakeApi({1: ("2025-11-01", 2, "OFF")})
    loader(con, api).load_date(dt.date(2025, 11, 1))
    assert api.requested("standings") == api.requested("roster") == []
    loader(con, api).load_season("20252026")
    assert api.requested("standings") == api.requested("roster") == []


def test_no_standings_out_of_season_means_no_rosters(con):
    api = FakeApi({})
    api.rosters = {}
    run = loader(con, api)
    run.load_date(dt.date(2025, 12, 30))
    assert api.requested("roster") == []
    assert run.outcomes["failed"] == 0
