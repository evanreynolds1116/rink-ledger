"""Every page runs on the saved files, with every choice of season and measure."""

import os
import re
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAGES = sorted(page.stem for page in (HERE / "views").glob("*.py"))


@pytest.fixture
def page(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    return lambda name: AppTest.from_file(HERE / "views" / f"{name}.py", default_timeout=30).run()


@pytest.mark.parametrize("name", PAGES)
def test_page_runs_for_every_season(page, name):
    app = page(name)
    assert not app.exception
    names = [box.label for box in app.selectbox]
    if "Season" in names:
        where = names.index("Season")
        for position, season in enumerate(app.selectbox[where].options):
            app.selectbox[where].select_index(position).run()
            assert not app.exception, season


@pytest.mark.parametrize("name", PAGES)
def test_page_runs_for_every_measure(page, name):
    app = page(name)
    for group in app.button_group:
        for option in group.options:
            label = getattr(option, "content", option)
            assert not group.set_value(label).run().exception, label


def test_every_team_has_a_full_roster_page(page):
    app = page("team_rosters")
    teams = app.selectbox(key="roster_team")
    assert len(teams.options) == 32
    data = (HERE / "data" / "rosters.parquet").as_posix()
    with duckdb.connect() as con:
        sizes = dict(con.execute(f"select team, count(*) from '{data}' group by 1").fetchall())
    for team, size in sizes.items():
        app.selectbox(key="roster_team").set_value(team).run()
        assert not app.exception, team
        # Forwards, defense and goalies: nobody left out, nobody twice.
        assert [len(table.value) > 0 for table in app.dataframe] == [True] * 3, team
        assert sum(len(table.value) for table in app.dataframe) == size, team


def test_age_counts_only_birthdays_that_have_come(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import common

    born = pd.Series(pd.to_datetime(["2000-12-27", "2000-12-28", "2000-12-29", "2004-02-29"]))
    assert common.age(born, pd.Timestamp("2026-12-28")).tolist() == [26, 26, 25, 22]


def test_a_skater_who_never_shot_still_has_a_card(page):
    app = page("player_cards")
    skaters = app.selectbox[0]
    data = (HERE / "data" / "skaters.parquet").as_posix()
    with duckdb.connect() as con:
        never_shot = con.execute(
            f"select player_id from '{data}' group by 1 having max(expected_goals) is null limit 1"
        ).fetchone()[0]
    assert not skaters.set_value(never_shot).run().exception


@pytest.mark.parametrize("name", ["team_trends", "shot_funnel"])
def test_the_team_stays_chosen_when_the_season_changes(page, name):
    app = page(name)
    app.selectbox(key="team").set_value("Dallas Stars").run()
    app.selectbox[0].select_index(1).run()
    assert app.selectbox(key="team").value == "Dallas Stars"


def test_every_exported_metric_is_defined_in_the_semantic_layer(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import export

    models = "\n".join(p.read_text("utf-8") for p in (ROOT / "dbt" / "models").rglob("*.yml"))
    defined = set(re.findall(r"- name: (\w+)", models))
    used = {
        name for metrics, _, _ in export.QUERIES.values() if metrics for name in metrics.split(",")
    }
    assert used <= defined


def test_a_new_export_is_shown_without_a_restart(monkeypatch, tmp_path):
    # The public site keeps running while a merge replaces its files.
    monkeypatch.syspath_prepend(str(HERE))
    import common

    monkeypatch.setattr(common, "DATA", tmp_path)
    target = tmp_path / "about.parquet"
    for time, value in enumerate(("old", "new"), start=1):
        duckdb.sql(f"copy (select '{value}' as v) to '{target.as_posix()}' (format parquet)")
        os.utime(target, (time, time))
        assert common.load("about")["v"].iloc[0] == value
