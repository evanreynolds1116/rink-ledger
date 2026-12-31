"""Compare our shot attempts with MoneyPuck's, an outside count.

Results: docs/adr/0024-shot-attempt-check.md

Run by hand, never in tests or the nightly run. First download the team game-by-game file
listed at https://moneypuck.com/data.htm. Keep it out of the repo: it is free for
non-commercial use with credit to MoneyPuck.com, but nothing says it may be shared again.

    uv run python ingest/scripts/compare_moneypuck.py all_teams.csv
    uv run python ingest/scripts/compare_moneypuck.py all_teams.csv --games

The first compares regular-season totals saved for the dashboard, so it needs no warehouse.
`--games` compares every team in every game in the warehouse at RINK_DUCKDB_PATH.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb

from rink.cli import DEFAULT_DATABASE

ROOT = Path(__file__).resolve().parents[2]
FUNNEL = ROOT / "dashboard" / "data" / "funnel.parquet"
TEAMS = ROOT / "dbt" / "seeds" / "nhl_teams.csv"

# Our name: MoneyPuck's name.
COUNTS = {
    "shot_attempts": "shotAttemptsFor",
    "unblocked_attempts": "unblockedShotAttemptsFor",
    "shots_on_goal": "shotsOnGoalFor",
    "goals": "goalsFor",
}


def load_moneypuck(con: duckdb.DuckDBPyConnection, file: Path) -> None:
    counts = ", ".join(f"{theirs}::integer as {ours}" for ours, theirs in COUNTS.items())
    con.execute(
        f"""
        create temp table moneypuck as
        select
            season * 10000 + season + 1 as season_id,
            gameId as game_id,
            playerTeam as team_abbrev,
            situation,
            playoffGame = 1 as is_playoffs,
            {counts}
        from read_csv(?)
        """,
        [str(file)],
    )


def season_totals(con: duckdb.DuckDBPyConnection) -> dict[str, list[tuple]]:
    """Per count and season: teams, ours, theirs, the difference, the largest for one team."""
    totals = ", ".join(f"sum({name}) as {name}" for name in COUNTS)
    con.execute(f"""
        create or replace temp table seasons as
        with ours as (
            select funnel.*, teams.team_abbrev
            from funnel inner join teams on funnel.team = teams.team_name
        ),
        theirs as (
            select season_id, team_abbrev, {totals}
            from moneypuck
            where situation = 'all' and not is_playoffs
                and season_id >= (select min(season_id) from ours)
            group by all
        )
        select season_id, ours, theirs
        from ours full join theirs using (season_id, team_abbrev)
    """)
    # An unmatched side is a row of nulls, which `is null` does not catch.
    unmatched = "select count(*) from seasons where ours.goals is null or theirs.goals is null"
    if con.execute(unmatched).fetchone()[0]:
        raise SystemExit("The two sources do not cover the same teams and seasons.")
    return {
        name: con.execute(f"""
            select
                season_id,
                count(*),
                sum(ours.{name})::integer,
                sum(theirs.{name})::integer,
                sum(ours.{name} - theirs.{name})::integer,
                max(abs(ours.{name} - theirs.{name}))::integer
            from seasons group by season_id order by season_id
        """).fetchall()
        for name in COUNTS
    }


def game_matches(con: duckdb.DuckDBPyConnection) -> dict[str, tuple[int, int]]:
    """Per count: team-games found in both sources, and how many are equal."""
    con.execute("""
        create or replace temp table games as
        with penalty_shots as (
            select game_id, team_id, count(*) as penalty_shots
            from core.fct_shot_attempts
            where strength_category = 'penalty_shot'
            group by all
        )
        select
            ours.game_id,
            teams.team_abbrev,
            ours.shot_attempts_for as shot_attempts,
            ours.shot_attempts_for + coalesce(penalty_shots.penalty_shots, 0)
                as "shot_attempts, penalty shots added",
            ours.shot_attempts_for_5v5 as shot_attempts_5v5,
            ours.unblocked_attempts_for as unblocked_attempts,
            ours.unblocked_attempts_for + coalesce(penalty_shots.penalty_shots, 0)
                as "unblocked_attempts, penalty shots added",
            ours.shots_on_goal_for as shots_on_goal,
            ours.goals_for as goals,
            theirs as moneypuck,
            five as moneypuck_5v5
        from hockey.fct_team_game as ours
        inner join core.dim_team as teams using (team_id)
        left join penalty_shots using (game_id, team_id)
        inner join moneypuck as theirs
            on ours.game_id = theirs.game_id
            and teams.team_abbrev = theirs.team_abbrev
            and theirs.situation = 'all'
        inner join moneypuck as five
            on ours.game_id = five.game_id
            and teams.team_abbrev = five.team_abbrev
            and five.situation = '5on5'
    """)
    pairs = {
        "shot_attempts": "moneypuck.shot_attempts",
        "shot_attempts, penalty shots added": "moneypuck.shot_attempts",
        "shot_attempts_5v5": "moneypuck_5v5.shot_attempts",
        "unblocked_attempts": "moneypuck.unblocked_attempts",
        "unblocked_attempts, penalty shots added": "moneypuck.unblocked_attempts",
        "shots_on_goal": "moneypuck.shots_on_goal",
        "goals": "moneypuck.goals",
    }
    return {
        ours: con.execute(
            f'select count(*), count(*) filter (where "{ours}" = {theirs}) from games'
        ).fetchone()
        for ours, theirs in pairs.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path, help="MoneyPuck's all_teams.csv")
    parser.add_argument("--games", action="store_true", help="compare games in the warehouse")
    args = parser.parse_args()

    if args.games:
        database = os.environ.get("RINK_DUCKDB_PATH", DEFAULT_DATABASE)
        with duckdb.connect(database, read_only=True) as con:
            load_moneypuck(con, args.file)
            for name, (total, equal) in game_matches(con).items():
                print(f"{name}: {equal:,} of {total:,} team-games equal")
        return

    with duckdb.connect() as con:
        load_moneypuck(con, args.file)
        con.execute(f"create table funnel as from '{FUNNEL.as_posix()}'")
        con.execute(f"create table teams as from '{TEAMS.as_posix()}'")
        for name, rows in season_totals(con).items():
            print(f"\n{name}\nseason    teams     ours   theirs  difference  largest for a team")
            for season_id, teams, ours, theirs, difference, largest in rows:
                print(
                    f"{season_id} {teams:>6} {ours:>8,} {theirs:>8,} {difference:>11} {largest:>19}"
                )


if __name__ == "__main__":
    main()
