"""The shot attempt check, on small made-up numbers in MoneyPuck's column layout."""

import compare_moneypuck as check
import duckdb
import pytest

HEADER = (
    "season,gameId,playerTeam,situation,playoffGame,"
    "shotAttemptsFor,unblockedShotAttemptsFor,shotsOnGoalFor,goalsFor"
)


@pytest.fixture
def con():
    with duckdb.connect() as connection:
        yield connection


def load(con, tmp_path, *rows):
    file = tmp_path / "all_teams.csv"
    file.write_text("\n".join([HEADER, *rows]) + "\n")
    check.load_moneypuck(con, file)


def test_season_totals_leave_out_playoffs_and_other_situations(con, tmp_path):
    load(
        con,
        tmp_path,
        "2025,1,DET,all,0,60,45,30,3",
        "2025,2,DET,all,0,50,40,20,2",
        "2025,2,DET,5on5,0,40,30,15,1",
        "2025,3,DET,all,1,70,50,35,4",
    )
    con.execute("create table teams as select 'DET' as team_abbrev, 'Detroit' as team_name")
    con.execute("""
        create table funnel as
        select 20252026 as season_id, 'Detroit' as team, 109 as shot_attempts,
            84 as unblocked_attempts, 50 as shots_on_goal, 5 as goals
        union all select 20252026, 'League', 999, 999, 999, 999
    """)
    # season, teams, ours, theirs, difference, largest team difference
    assert check.season_totals(con)["shot_attempts"] == [(20252026, 1, 109, 110, -1, 1)]
    assert check.season_totals(con)["goals"] == [(20252026, 1, 5, 5, 0, 0)]


def test_a_team_missing_from_one_side_is_an_error(con, tmp_path):
    load(con, tmp_path, "2025,1,DET,all,0,60,45,30,3")
    con.execute("create table teams as select 'DET' as team_abbrev, 'Detroit' as team_name")
    con.execute("""
        create table funnel as
        select 20242025 as season_id, 'Detroit' as team, 60 as shot_attempts,
            45 as unblocked_attempts, 30 as shots_on_goal, 3 as goals
    """)
    with pytest.raises(SystemExit, match="do not cover the same teams"):
        check.season_totals(con)


def test_games_are_compared_with_and_without_penalty_shots(con, tmp_path):
    load(
        con,
        tmp_path,
        "2025,1,DET,all,0,61,46,30,3",
        "2025,1,DET,5on5,0,40,30,20,1",
        "2025,1,NYR,all,0,50,40,20,2",
        "2025,1,NYR,5on5,0,35,28,15,1",
    )
    con.execute("create schema core")
    con.execute("create schema hockey")
    con.execute("""
        create table core.dim_team as
        select * from (values (17, 'DET'), (3, 'NYR')) as t(team_id, team_abbrev)
    """)
    con.execute("""
        create table hockey.fct_team_game as
        select * from (values
            (1, 17, 60, 45, 30, 3, 40),
            (1, 3, 50, 40, 20, 2, 35)
        ) as t(game_id, team_id, shot_attempts_for, unblocked_attempts_for,
            shots_on_goal_for, goals_for, shot_attempts_for_5v5)
    """)
    con.execute("""
        create table core.fct_shot_attempts as
        select 1 as game_id, 17 as team_id, 'penalty_shot' as strength_category
    """)
    results = check.game_matches(con)
    # team-games, equal
    assert results["shot_attempts"] == (2, 1)
    assert results["shot_attempts, penalty shots added"] == (2, 2)
    assert results["shot_attempts_5v5"] == (2, 2)
    assert results["goals"] == (2, 2)
