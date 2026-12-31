"""Which files an export replaces. The nightly run commits whatever changed."""

import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export


def save(folder: Path, name: str, sql: str) -> Path:
    folder.mkdir(exist_ok=True)
    target = folder / f"{name}.parquet"
    duckdb.sql(f"copy ({sql}) to '{target.as_posix()}' (format parquet)")
    return target


@pytest.fixture
def folders(tmp_path):
    fresh, data = tmp_path / "fresh", tmp_path / "data"
    for folder in (fresh, data):
        save(folder, "about", "select date '2026-12-28' as games_through")
    return fresh, data


SKATERS = "select 1 as id, 'A' as name, 0.5::double as share, null::double as pdo"


def test_a_rounding_difference_is_not_a_change(folders):
    fresh, data = folders
    old = save(data, "skaters", SKATERS)
    save(fresh, "skaters", SKATERS.replace("0.5::double", "0.5::double + 1e-15"))
    before = old.read_bytes()
    assert export.replace_changed(fresh, data) == []
    assert old.read_bytes() == before


@pytest.mark.parametrize(
    "new",
    [
        SKATERS.replace("0.5", "0.501"),
        SKATERS.replace("'A'", "'B'"),
        SKATERS.replace("null::double", "1.0::double"),
        SKATERS + ", 97 as sweater_number",
        SKATERS + " union all select 2, 'C', 0.4, 1.0",
    ],
    ids=["number", "text", "was empty", "new column", "new row"],
)
def test_a_real_change_replaces_the_file(folders, new):
    fresh, data = folders
    old = save(data, "skaters", SKATERS)
    made = save(fresh, "skaters", new)
    assert export.replace_changed(fresh, data) == ["skaters"]
    assert old.read_bytes() == made.read_bytes()


def test_the_first_export_saves_every_file(folders, tmp_path):
    fresh, _ = folders
    save(fresh, "skaters", SKATERS)
    assert export.replace_changed(fresh, tmp_path / "empty") == ["about", "skaters"]


@pytest.mark.parametrize("day", ["date '2026-12-27'", "null::date"], ids=["older", "no games"])
def test_an_older_database_replaces_nothing(folders, day):
    fresh, data = folders
    old = save(data, "skaters", SKATERS)
    before = old.read_bytes()
    save(fresh, "skaters", SKATERS.replace("'A'", "'B'"))
    save(fresh, "about", f"select {day} as games_through")
    with pytest.raises(SystemExit, match="rink pull"):
        export.replace_changed(fresh, data)
    assert old.read_bytes() == before
