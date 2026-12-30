"""Copying to and from the hosted warehouse, with a second DuckDB file as the host."""

import duckdb
import pytest

from rink.cli import main
from rink.hosted import HistoryAtRisk, open_copier
from rink.loaders import RawStore


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "local.duckdb", str(tmp_path / "hosted.duckdb")


def run(path, *statements):
    with duckdb.connect(str(path)) as con:
        for statement in statements:
            result = con.execute(statement)
        return result.fetchall()


def add_game(path, game_id, body=b"{}"):
    with duckdb.connect(str(path)) as con:
        store = RawStore(con, "run")
        store.save("boxscore", game_id, "url", body)
        store.log("boxscore", game_id, "url", "inserted", 200, 1)


def build(path, *names, history=("a",)):
    """Stand in for dbt: one snapshot and some finished tables."""
    rows = ", ".join(f"('{scd_id}')" for scd_id in history)
    run(
        path,
        "create schema if not exists snapshots",
        "create schema if not exists core",
        f"create or replace table snapshots.snap as select * from (values {rows}) t(dbt_scd_id)",
        *(f"create or replace table core.{name} as select 1 as id" for name in names),
    )


def test_a_night_on_a_fresh_machine_keeps_everything(paths, tmp_path):
    local, hosted = paths
    add_game(local, 1)
    build(local, "dim_game")
    with open_copier(local, hosted) as copier:
        copier.push_raw()
        copier.push_models()

    fresh = tmp_path / "runner.duckdb"
    with open_copier(fresh, hosted) as copier:
        copier.pull()
    assert run(fresh, "select dbt_scd_id from snapshots.snap") == [("a",)]
    add_game(fresh, 2)
    build(fresh, "dim_game", history=("a", "b"))
    with open_copier(fresh, hosted) as copier:
        assert copier.push_raw()["raw.boxscore"] == 1
        copier.push_models()

    assert run(hosted, "select game_id from raw.boxscore order by 1") == [(1,), (2,)]
    assert run(hosted, "select count(*) from raw._load_log") == [(2,)]
    assert run(hosted, "select dbt_scd_id from snapshots.snap order by 1") == [("a",), ("b",)]


def test_pushing_twice_adds_nothing(paths):
    local, hosted = paths
    add_game(local, 1)
    with open_copier(local, hosted) as copier:
        copier.push_raw()
        assert set(copier.push_raw().values()) == {0}


@pytest.mark.parametrize("step", ["push_raw", "push_models"])
def test_push_is_refused_when_the_host_has_newer_raw_data(paths, step):
    local, hosted = paths
    add_game(local, 1)
    add_game(hosted, 2)
    with open_copier(local, hosted) as copier, pytest.raises(HistoryAtRisk, match=r"raw\.boxscore"):
        getattr(copier, step)()


@pytest.mark.parametrize("local_history", [("a",), None])
def test_push_is_refused_when_it_would_lose_snapshot_history(paths, local_history):
    local, hosted = paths
    build(hosted, history=("a", "b"))
    if local_history:
        build(local, history=local_history)
    with open_copier(local, hosted) as copier, pytest.raises(HistoryAtRisk, match="snapshots"):
        copier.push_models()
    assert run(hosted, "select count(*) from snapshots.snap") == [(2,)]


def test_pull_is_refused_when_the_local_file_has_its_own_data(paths):
    local, hosted = paths
    add_game(local, 1)
    with open_copier(local, hosted) as copier, pytest.raises(HistoryAtRisk):
        copier.pull()


def test_models_that_no_longer_exist_are_removed(paths):
    local, hosted = paths
    build(hosted, "dim_old")
    build(local, "dim_new")
    with open_copier(local, hosted) as copier:
        copier.push_models()
    tables = "select table_name from duckdb_tables() where schema_name = 'core'"
    assert run(hosted, tables) == [("dim_new",)]


def test_a_push_that_breaks_partway_changes_nothing(paths, monkeypatch):
    local, hosted = paths
    build(hosted, "dim_a")
    build(local, "dim_a", "dim_b", history=("a", "b"))
    with open_copier(local, hosted) as copier:
        counts = iter([2, 2, 1])
        monkeypatch.setattr(copier, "_count", lambda *_: next(counts))
        with pytest.raises(StopIteration):
            copier.push_models()
    assert run(hosted, "select count(*) from snapshots.snap") == [(1,)]


def test_the_command_line_reports_a_refusal(paths, monkeypatch, capsys):
    local, hosted = paths
    add_game(local, 1)
    add_game(hosted, 2)
    monkeypatch.setenv("RINK_DUCKDB_PATH", str(local))
    assert main(["push", "all", "--hosted", hosted]) == 1
    assert "Nothing copied" in capsys.readouterr().err


def test_each_table_is_announced_before_it_is_copied(paths):
    local, hosted = paths
    add_game(local, 1)
    build(local, "dim_game")
    said = []
    with open_copier(local, hosted, report=said.append) as copier:
        assert said == [f"connecting to {hosted}"]
        copier.push_raw()
        copier.push_models()
    assert "copying raw.boxscore" in said
    assert said[-2:] == ["copying snapshots.snap", "copying core.dim_game"]


def test_an_odd_database_name_is_refused(paths):
    with pytest.raises(ValueError, match="usable"), open_copier(paths[0], "md:a; drop"):
        pass
