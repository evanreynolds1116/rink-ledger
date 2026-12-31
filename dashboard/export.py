"""Save what the dashboard shows as small files, using only MetricFlow metrics.

    uv run python dashboard/export.py

Every number comes from `mf query`, so each one traces to a definition explained in
docs/metrics.md. Rosters come the same way, as player details without a metric. This script
joins and renames the results. It never calculates a metric. The nightly run commits the
files it changes (docs/adr/0020-dashboard-refresh.md).
"""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner
from dbt_metricflow.cli.main import cli as metricflow

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"

REGULAR_SEASON = "{{ Dimension('game__game_type') }} = 'regular_season'"
SEASON = "game__season_id"
SKATER = "player,player__player_name"
NOT_GOALIES = "{{ Dimension('player__position_code') }} != 'G'"
TEAM_5V5 = "{{ Dimension('team_game_strength__is_5v5') }}"
TEAM_SHARES = "team_corsi_for_pct,team_expected_goals_for_pct,team_pdo"
FUNNEL = (
    "shot_attempts,unblocked_attempts,shots_on_goal,goals,unblocked_rate,on_goal_rate,shooting_pct"
)
SHOT_MAP = "unblocked_attempts,goals,goal_rate"
RINK = "shot__rink_x,shot__rink_y"
SHOT_5V5 = "{{ Dimension('shot__is_5v5') }}"

BIO = (
    *("player_name", "position_code", "shoots_catches", "birth_date__day", "birth_country"),
    *("height_inches", "weight_pounds", "draft_year", "draft_overall_pick"),
    *("roster_team_abbrev", "roster_sweater_number"),
)
ROSTER = ",".join(["player", *(f"player__{name}" for name in BIO)])

# name: (metrics, group by, filters besides the regular season)
QUERIES = {
    "shot_map_by_season": (SHOT_MAP, f"{RINK},{SEASON}", [SHOT_5V5]),
    "shot_map_all": (SHOT_MAP, RINK, [SHOT_5V5]),
    "team_seasons": (TEAM_SHARES, f"team__team_name,{SEASON}", [TEAM_5V5]),
    "team_months": (
        f"team_games,{TEAM_SHARES}",
        f"team__team_name,{SEASON},metric_time__month",
        [TEAM_5V5],
    ),
    "funnel_teams": (FUNNEL, f"team__team_name,{SEASON}", []),
    "funnel_league": (FUNNEL, SEASON, []),
    "skater_scoring": (
        "games_played,ice_time_minutes,points,points_per_60",
        f"{SKATER},player__position_code,{SEASON}",
        [NOT_GOALIES],
    ),
    "skater_shooting": (
        "goals,goals_with_xg,expected_goals,goals_above_expected",
        f"{SKATER},{SEASON}",
        [NOT_GOALIES],
    ),
    "skater_on_ice": (
        "corsi_for_pct,expected_goals_for_pct,pdo",
        f"{SKATER},{SEASON}",
        ["{{ Dimension('player_game_strength__is_5v5') }}"],
    ),
    "skater_teams": (
        "games_played",
        f"player,team__team_abbrev,{SEASON}",
        [NOT_GOALIES],
    ),
    "skater_numbers": (
        "games_played",
        f"player,team__team_abbrev,player_game__sweater_number,{SEASON}",
        [NOT_GOALIES],
    ),
    "goalie_games": (
        "games_played",
        f"player,{SEASON}",
        ["{{ Dimension('player__position_code') }} = 'G'"],
    ),
    # No metric: the players on a current roster, one row each.
    "roster_players": ("", ROSTER, ["{{ Dimension('player__roster_team_abbrev') }} is not null"]),
    "days": ("team_shot_attempts", "metric_time__day", []),
}

# One file per page. Only joins, names and order.
FILES = {
    "shot_map": """
        select game__season_id as season_id, shot__rink_x as x, shot__rink_y as y,
            unblocked_attempts, goals, goal_rate
        from shot_map_by_season
        where unblocked_attempts > 0  -- some squares only have blocked shots
        union all by name
        select null as season_id, shot__rink_x as x, shot__rink_y as y,
            unblocked_attempts, goals, goal_rate
        from shot_map_all
        where unblocked_attempts > 0
        order by season_id, x, y
    """,
    "team_seasons": """
        select game__season_id as season_id, team__team_name as team,
            team_corsi_for_pct, team_expected_goals_for_pct, team_pdo
        from team_seasons order by all
    """,
    "team_months": """
        select game__season_id as season_id, team__team_name as team,
            metric_time__month::date as month, team_games as games,
            team_corsi_for_pct, team_expected_goals_for_pct, team_pdo
        from team_months order by all
    """,
    "funnel": f"""
        select game__season_id as season_id, team__team_name as team, {FUNNEL}
        from funnel_teams
        union all by name
        select game__season_id as season_id, 'League' as team, {FUNNEL}
        from funnel_league
        order by season_id, team
    """,
    "skaters": """
        select
            scoring.player as player_id,
            scoring.player__player_name as player,
            scoring.player__position_code as position,
            scoring.game__season_id as season_id,
            teams.teams, numbers.sweater_number,
            scoring.games_played, scoring.ice_time_minutes, scoring.points, scoring.points_per_60,
            coalesce(shooting.goals, 0) as goals,  -- no row if the skater never shot
            shooting.goals_with_xg, shooting.expected_goals, shooting.goals_above_expected,
            on_ice.corsi_for_pct, on_ice.expected_goals_for_pct, on_ice.pdo
        from skater_scoring as scoring
        left join skater_shooting as shooting using (player, game__season_id)
        left join skater_on_ice as on_ice using (player, game__season_id)
        left join (
            select player, game__season_id,
                string_agg(
                    team__team_abbrev, ', ' order by games_played desc, team__team_abbrev
                ) as teams
            from skater_teams where games_played > 0 group by all
        ) as teams using (player, game__season_id)
        left join (
            -- The number worn most for the first team listed above.
            select player, game__season_id, player_game__sweater_number as sweater_number
            from skater_numbers as worn
            inner join skater_teams as teams using (player, game__season_id, team__team_abbrev)
            where worn.games_played > 0
            qualify row_number() over (
                partition by player, game__season_id
                order by
                    teams.games_played desc, team__team_abbrev,
                    worn.games_played desc, sweater_number
            ) = 1
        ) as numbers using (player, game__season_id)
        where scoring.games_played > 0
        order by player_id, season_id
    """,
    "rosters": """
        with latest as (select max(game__season_id) as season_id from skater_scoring)
        select
            bio.player__roster_team_abbrev as team,
            bio.player as player_id,
            bio.player__player_name as player,
            bio.player__position_code as position,
            bio.player__roster_sweater_number as sweater_number,
            bio.player__shoots_catches as shoots_catches,
            bio.player__birth_date__day::date as birth_date,
            bio.player__birth_country as birth_country,
            bio.player__height_inches as height_inches,
            bio.player__weight_pounds as weight_pounds,
            bio.player__draft_year as draft_year,
            bio.player__draft_overall_pick as draft_overall_pick,
            latest.season_id,
            -- Totals for the season, with every team the player was on.
            coalesce(scoring.games_played, goalies.games_played, 0) as games_played,
            coalesce(shooting.goals, 0) as goals,
            coalesce(scoring.points, 0) as points,
            on_ice.expected_goals_for_pct
        from roster_players as bio
        cross join latest
        left join skater_scoring as scoring
            on bio.player = scoring.player and latest.season_id = scoring.game__season_id
        left join skater_shooting as shooting
            on bio.player = shooting.player and latest.season_id = shooting.game__season_id
        left join skater_on_ice as on_ice
            on bio.player = on_ice.player and latest.season_id = on_ice.game__season_id
        left join goalie_games as goalies
            on bio.player = goalies.player and latest.season_id = goalies.game__season_id
        order by team, player_id
    """,
    "about": "select max(metric_time__day)::date as games_through from days",
}


def run_query(name: str, folder: Path) -> None:
    """Run one query with MetricFlow's own command line, kept in this process for speed."""
    metrics, group_by, filters = QUERIES[name]
    raw, clean = folder / f"{name}.raw.csv", folder / f"{name}.csv"
    # Without a metric there are no games to filter.
    where = " and ".join([REGULAR_SEASON, *filters] if metrics else filters)
    metricflow.main(
        [
            *("query", "--quiet", *(["--metrics", metrics] if metrics else [])),
            *("--group-by", group_by),
            *("--where", where, "--csv", str(raw)),
        ],
        standalone_mode=False,
    )
    # On Windows, mf puts a blank line after every row.
    with raw.open(encoding="utf-8", newline="") as source:
        rows = [row for row in csv.reader(source) if row]
    with clean.open("w", encoding="utf-8", newline="") as target:
        csv.writer(target).writerows(rows)
    print(f"  {name}: {len(rows) - 1} rows", flush=True)


def same(con: duckdb.DuckDBPyConnection, old: Path, new: Path) -> bool:
    """Whether two files hold the same rows. Sums can differ in the last decimals between runs."""

    def describe(path: Path) -> tuple:
        file = f"'{path.as_posix()}'"
        columns = con.execute(f"select column_name, column_type from (describe from {file})")
        return columns.fetchall(), con.execute(f"select count(*) from {file}").fetchone()

    if describe(old) != describe(new):
        return False
    differs = " or ".join(
        f"old.{name} is distinct from new.{name}"
        + (f" and coalesce(abs(old.{name} - new.{name}) > 1e-9, true)" if kind == "DOUBLE" else "")
        for name, kind in describe(new)[0]
    )
    # Every file is sorted, so rows line up by position.
    pairs = f"'{old.as_posix()}' as old positional join '{new.as_posix()}' as new"
    return con.execute(f"select count(*) from {pairs} where {differs}").fetchone() == (0,)


def replace_changed(fresh: Path, data: Path) -> list[str]:
    """Copy the files that changed from `fresh` to `data`, and return their names."""

    def games_through(folder: Path):
        file = (folder / "about.parquet").as_posix()
        return con.execute(f"select games_through from '{file}'").fetchone()[0]

    data.mkdir(exist_ok=True)
    changed = []
    with duckdb.connect() as con:
        if (data / "about.parquet").exists():
            old, new = games_through(data), games_through(fresh)
            if new is None or new < old:
                raise SystemExit(
                    f"The dashboard has games through {old}, but this database only has them "
                    f"through {new}. Nothing was replaced. Run `rink pull` and build first."
                )
        for made in sorted(fresh.glob("*.parquet")):
            saved = data / made.name
            if saved.exists() and same(con, saved, made):
                continue
            shutil.copyfile(made, saved)
            changed.append(made.stem)
    return changed


def write_files(folder: Path) -> None:
    fresh = folder / "fresh"
    fresh.mkdir()
    with duckdb.connect() as con:
        for name in QUERIES:
            source = (folder / f"{name}.csv").as_posix()
            con.execute(f"create table {name} as from read_csv('{source}', nullstr=['', 'None'])")
        for name, sql in FILES.items():
            target = (fresh / f"{name}.parquet").as_posix()
            con.execute(f"copy ({sql}) to '{target}' (format parquet, compression zstd)")
            rows = con.execute(f"select count(*) from '{target}'").fetchone()[0]
            print(f"{name}.parquet: {rows} rows")
    print("changed:", ", ".join(replace_changed(fresh, DATA)) or "nothing")


def main() -> None:
    os.chdir(ROOT)
    os.environ.update(DBT_PROJECT_DIR="dbt", DBT_PROFILES_DIR="dbt")
    # Points MetricFlow at the database in RINK_DUCKDB_PATH.
    if not dbtRunner().invoke(["parse", "--quiet"]).success:
        raise SystemExit("dbt parse failed")
    with tempfile.TemporaryDirectory() as folder:
        for name in QUERIES:
            run_query(name, Path(folder))
        write_files(Path(folder))


if __name__ == "__main__":
    # On Windows, MetricFlow writes accented names wrongly unless Python started in UTF-8 mode.
    if sys.flags.utf8_mode:
        main()
    else:
        raise SystemExit(subprocess.call([sys.executable, "-X", "utf8", __file__]))
