import datetime as dt
import hashlib
import itertools
from pathlib import Path

import duckdb
import pytest
from load_fixtures import load_fixtures

from rink import loaders
from rink.loaders import RAW_TABLES, RawStore

FIXTURES = Path(__file__).parent / "fixtures"
GAME = 2026020510
URL = "https://example.test/game"


@pytest.fixture
def con(monkeypatch):
    ticks = (dt.datetime(2026, 1, 1) + dt.timedelta(minutes=n) for n in itertools.count())
    monkeypatch.setattr(loaders, "utc_now", lambda: next(ticks))
    with duckdb.connect(":memory:") as connection:
        yield connection


def test_payload_is_stored_exactly_as_received(con):
    body = (FIXTURES / f"play_by_play_{GAME}.json").read_bytes()
    assert RawStore(con, "run").save("play_by_play", GAME, URL, body) == "inserted"
    payload, payload_hash, url = con.execute(
        "select payload::varchar, _payload_hash, _source_url from raw.play_by_play"
    ).fetchone()
    assert payload.encode() == body
    assert payload_hash == hashlib.sha256(body).hexdigest()
    assert url == URL


def test_only_changed_payloads_create_versions(con):
    store = RawStore(con, "run")
    bodies = [b'{"v": 1}', b'{"v": 1}', b'{"v": 2}', b'{"v": 1}']
    outcomes = [store.save("boxscore", GAME, URL, body) for body in bodies]
    # Changing back to an earlier payload is a new version, not a duplicate.
    assert outcomes == ["inserted", "unchanged", "inserted", "inserted"]


def test_games_are_versioned_independently(con):
    store = RawStore(con, "run")
    assert store.save("boxscore", 1, URL, b"{}") == "inserted"
    assert store.save("boxscore", 2, URL, b"{}") == "inserted"
    assert store.loaded_keys("boxscore") == {1, 2}
    assert store.loaded_keys("play_by_play") == set()


def test_reopening_a_warehouse_keeps_its_data(con):
    RawStore(con, "first").save("boxscore", GAME, URL, b"{}")
    assert RawStore(con, "second").loaded_keys("boxscore") == {GAME}


def test_known_player_ids_come_from_real_boxscores_and_rosters(con):
    store = RawStore(con, "run")
    assert store.known_player_ids() == set()
    store.save("boxscore", GAME, URL, (FIXTURES / f"boxscore_{GAME}.json").read_bytes())
    assert len(store.known_player_ids()) == 40
    roster = (FIXTURES / "roster_DET_20262027.json").read_bytes()
    store.save("rosters", "DET-20262027", URL, roster)
    assert 8478891 in store.known_player_ids()
    assert len(store.known_player_ids()) > 40


def test_fixture_loader_fills_every_raw_table():
    with duckdb.connect(":memory:") as fresh:
        assert load_fixtures(fresh) == dict.fromkeys(RAW_TABLES, 1) | {"shift_reports": 2}
        assert fresh.execute("select roster_key from raw.rosters").fetchone() == ("DET-20262027",)
