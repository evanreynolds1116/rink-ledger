"""Badges cover every team in the data and can be read."""

from pathlib import Path

import duckdb
import pytest

DATA = Path(__file__).resolve().parent / "data"


@pytest.fixture
def teams(monkeypatch):
    monkeypatch.syspath_prepend(str(DATA.parent))
    import teams

    return teams


def column(sql: str) -> set:
    with duckdb.connect() as con:
        return {row[0] for row in con.execute(sql.format(data=DATA.as_posix())).fetchall()}


def test_every_team_in_the_data_has_a_badge(teams):
    names = column("select team from '{data}/funnel.parquet' where team != 'League'")
    short = column("select unnest(string_split(teams, ', ')) from '{data}/skaters.parquet'")
    assert names == set(teams.ABBREVIATIONS)
    assert short == set(teams.TEAMS)


def test_badge_text_is_readable_on_every_team_color(teams):
    # 4.5 is the accessibility standard for normal text (WCAG AA).
    ratios = {t: teams.contrast(teams.text_on(c), c) for t, (_, c, _) in teams.TEAMS.items()}
    assert {t: r for t, r in ratios.items() if r < 4.5} == {}


def test_contrast_matches_the_standard(teams):
    assert teams.contrast("#000000", "#ffffff") == pytest.approx(21)
    assert teams.contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


def test_a_traded_player_wears_the_first_team_and_shows_both(teams):
    plate = teams.nameplate("Test Player", "C", 9, ["EDM", "CAR"], "2026-27")
    assert plate.index("#00205b") < plate.index("#cd001a")
    assert ">EDM<" in plate and ">CAR<" in plate and ">9<" in plate


def test_names_cannot_add_markup(teams):
    plate = teams.nameplate("<b>O'Reilly</b>", "C", 9, ["EDM"], "2026-27")
    assert "<b>" not in plate


def test_every_skater_has_a_number_and_position(teams):
    missing = column("select player_id from '{data}/skaters.parquet' where sweater_number is null")
    assert missing == set()
    assert column("select position from '{data}/skaters.parquet'") <= set(teams.POSITIONS)
