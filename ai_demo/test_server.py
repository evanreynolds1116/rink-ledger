"""The real server, asked over MCP, gives the same answers as plain SQL on the tables.

This needs a built warehouse, so it is skipped without one. CI sets RINK_NEEDS_WAREHOUSE
after `dbt build`, so that a missing one fails there instead.
"""

import json
import os
import sys

import anyio
import duckdb
import pytest
from mcp import Client, StdioServerParameters
from metric_queries import MANIFEST, REPO

DATABASE = REPO / os.environ.get("RINK_DUCKDB_PATH", "rink_ledger.duckdb")
BUILT = DATABASE.exists() and MANIFEST.exists()
pytestmark = pytest.mark.skipif(
    not BUILT and not os.environ.get("RINK_NEEDS_WAREHOUSE"), reason="no built warehouse"
)

THIS_SEASON = "season_id = (select max(season_id) from core.dim_game where is_finished)"
REGULAR = f"{THIS_SEASON} and game_type_id = 2"

# The README's three questions and a 5v5 rate: what to ask the server, and the same in SQL.
QUESTIONS = {
    "best_defensemen": (
        dict(
            metrics=["expected_goals_for_pct"],
            group_by=["player__player_name"],
            five_on_five=True,
            filters=[{"field": "player_game__position_code", "value": "D"}],
            minimums=[{"metric": "ice_time_minutes", "at_least": 500}],
        ),
        f"""
        select
            player_id,
            round(sum(on_ice_xg_for_5v5) / sum(on_ice_xg_for_5v5 + on_ice_xg_against_5v5), 4)
        from hockey.fct_player_game
        where {REGULAR} and position_code = 'D'
        group by player_id
        having sum(toi_seconds) >= 500 * 60
        """,
    ),
    "leakiest_funnel": (
        dict(metrics=["on_goal_rate"], group_by=["team"], order="lowest"),
        f"""
        select
            team_id,
            -- Penalty shots are shots on goal but not attempts (docs/metrics.md).
            round(
                sum(is_official_shot_on_goal::int)
                / sum(is_unblocked_attempt::int) filter (strength_category != 'penalty_shot'), 4
            )
        from core.fct_shot_attempts
        where {REGULAR} and strength_category != 'shootout'
        group by team_id
        """,
    ),
    "best_finishers": (
        dict(metrics=["goals_above_expected"], group_by=["player__player_name"]),
        f"""
        select player_id, round(sum(is_goal::int) - sum(xg), 4)
        from core.fct_shot_attempts
        where {REGULAR} and xg is not null
        group by player_id
        """.replace("player_id", "shooter_player_id"),
    ),
    # The minimum has to count 5v5 minutes too.
    "best_scoring_rate": (
        dict(
            metrics=["points_per_60"],
            group_by=["player__player_name"],
            five_on_five=True,
            minimums=[{"metric": "skater_minutes", "at_least": 300}],
        ),
        f"""
        select player_id, round(sum(points_5v5) * 3600 / sum(toi_seconds_5v5), 4)
        from hockey.fct_player_game
        where {REGULAR} and not is_goalie
        group by player_id
        having sum(toi_seconds_5v5) >= 300 * 60
        """,
    ),
}


@pytest.fixture(scope="module")
def answers():
    """Ask everything in one session, because starting the server takes seconds."""

    async def ask():
        environment = {**os.environ, "RINK_DUCKDB_PATH": str(DATABASE), "PYTHONUTF8": "1"}
        parameters = StdioServerParameters(
            command=sys.executable, args=[str(REPO / "ai_demo/server.py")], env=environment
        )
        async with Client(parameters) as client:
            results = {
                name: await client.call_tool("query_metrics", {**request, "limit": 50})
                for name, (request, _) in QUESTIONS.items()
            }
            results["unknown_metric"] = await client.call_tool(
                "query_metrics", {"metrics": ["hits"]}
            )
            return results

    return anyio.run(ask)


@pytest.mark.parametrize("name", QUESTIONS)
def test_answers_match_sql(answers, name):
    request, sql = QUESTIONS[name]
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        expected = dict(connection.execute(sql).fetchall())
    assert not answers[name].is_error, answers[name].content
    answer = json.loads(answers[name].content[0].text)

    metric = request["metrics"][0]
    key = "team" if "team" in request["group_by"] else "player"
    rows = [row for row in answer["rows"] if row[metric] is not None]
    ranked = sorted(expected.values(), reverse=request.get("order") != "lowest")
    assert [row[metric] for row in rows] == pytest.approx(ranked[: len(rows)], abs=1e-4)
    assert len(rows) == min(len(expected), 50)
    for row in rows:
        assert row[metric] == pytest.approx(expected[row[key]], abs=1e-4)
    if request.get("minimums"):
        assert answer["rows_in_total"] == len(expected)


def test_a_bad_request_says_how_to_fix_it(answers):
    assert answers["unknown_metric"].is_error
    assert "No metric named hits" in answers["unknown_metric"].content[0].text
