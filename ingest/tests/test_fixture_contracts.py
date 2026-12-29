"""Contract tests: the fields recorded in docs/adr/0001-source-endpoints.md exist.

These read only saved fixtures (no network). When fixtures are refreshed with
ingest/scripts/capture_fixtures.py, a failure here means the API changed shape
and the ADR needs updating before any model relies on the field.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from rink.endpoints import (
    boxscore,
    play_by_play,
    players,
    rosters,
    schedule,
    shift_reports,
    shifts,
    standings,
)

FIXTURES = Path(__file__).parent / "fixtures"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text())


def load(endpoint: str) -> dict:
    [name] = [f for f, meta in MANIFEST["files"].items() if meta["endpoint"] == endpoint]
    return json.loads((FIXTURES / name).read_bytes())


@pytest.mark.parametrize("name", sorted(MANIFEST["files"]))
def test_fixture_matches_manifest_hash(name):
    body = (FIXTURES / name).read_bytes()
    assert hashlib.sha256(body).hexdigest() == MANIFEST["files"][name]["sha256"]
    assert MANIFEST["files"][name]["status"] == 200


def test_schedule_returns_a_week_of_games():
    schedule = load("schedule")
    assert len(schedule["gameWeek"]) == 7
    game = schedule["gameWeek"][0]["games"][0]
    for field in ("id", "season", "gameType", "gameState", "startTimeUTC", "venue"):
        assert field in game
    for field in ("id", "abbrev", "score"):
        assert field in game["homeTeam"] and field in game["awayTeam"]


def test_play_by_play_event_fields():
    pbp = load("play_by_play")
    play_fields = {
        "eventId",
        "sortOrder",
        "periodDescriptor",
        "timeInPeriod",
        "situationCode",
        "homeTeamDefendingSide",
        "typeCode",
        "typeDescKey",
    }
    for play in pbp["plays"]:
        assert play_fields <= play.keys()
    assert len({p["eventId"] for p in pbp["plays"]}) == len(pbp["plays"])
    assert all(len(p["situationCode"]) == 4 for p in pbp["plays"])


def test_play_by_play_shot_details():
    shots = ("shot-on-goal", "missed-shot", "goal")
    for play in load("play_by_play")["plays"]:
        if play["typeDescKey"] in shots:
            assert {"xCoord", "yCoord", "zoneCode", "shotType", "eventOwnerTeamId"} <= play[
                "details"
            ].keys()
        if play["typeDescKey"] == "blocked-shot":
            assert {"shootingPlayerId", "blockingPlayerId", "xCoord", "yCoord"} <= play[
                "details"
            ].keys()


def test_play_by_play_goals_carry_credit_and_match_final_score():
    pbp = load("play_by_play")
    goals = [p for p in pbp["plays"] if p["typeDescKey"] == "goal"]
    for goal in goals:
        assert {"scoringPlayerId", "homeScore", "awayScore"} <= goal["details"].keys()
    assert len(goals) == pbp["homeTeam"]["score"] + pbp["awayTeam"]["score"]


def test_boxscore_has_no_scoring_summary():
    """The plan expected one here; it is not. ADR 0001 records the alternative."""
    boxscore = load("boxscore")
    assert "summary" not in boxscore
    assert {"awayTeam", "homeTeam"} <= boxscore["playerByGameStats"].keys()


def test_landing_scoring_summary_links_to_play_by_play():
    landing_goals = [
        goal for period in load("landing")["summary"]["scoring"] for goal in period["goals"]
    ]
    pbp_goal_ids = {p["eventId"] for p in load("play_by_play")["plays"] if p["typeCode"] == 505}
    assert {g["eventId"] for g in landing_goals} == pbp_goal_ids
    for goal in landing_goals:
        assert {"playerId", "assists", "strength", "goalModifier"} <= goal.keys()


def test_shift_chart_mixes_goal_rows_with_shifts():
    rows = load("shifts")["data"]
    assert {r["typeCode"] for r in rows} == {505, 517}
    shift_fields = {"id", "gameId", "playerId", "teamId", "period", "startTime", "endTime"}
    for row in rows:
        assert shift_fields <= row.keys()
    goal_rows = [r for r in rows if r["typeCode"] == 505]
    assert all(r["duration"] is None and r["startTime"] == r["endTime"] for r in goal_rows)


def seconds(clock: str) -> int:
    minutes, rest = clock.split(":")
    return int(minutes) * 60 + int(rest)


@pytest.mark.parametrize("side", ["home", "away"])
def test_shift_report_has_the_same_shifts_as_the_chart(side):
    """ADR 0012: reports stand in for charts, so both must agree where both exist."""
    page = (FIXTURES / f"shift_report_2026020510_{side}.html").read_bytes()
    report = shift_reports.Payload.model_validate_json(shift_reports.to_json(page))
    report.check(f"2026020510-{side}")

    game = load("boxscore")
    sweaters = {
        player["sweaterNumber"]: player["playerId"]
        for group in game["playerByGameStats"][f"{side}Team"].values()
        for player in group
    }
    from_report = {
        (
            sweaters[shift.sweaterNumber],
            4 if shift.period == "OT" else int(shift.period),
            seconds(shift.startTime),
            seconds(shift.endTime),
        )
        for shift in report.shifts
    }
    from_chart = {
        (row["playerId"], row["period"], seconds(row["startTime"]), seconds(row["endTime"]))
        for row in load("shifts")["data"]
        if row["typeCode"] == 517 and row["teamId"] == game[f"{side}Team"]["id"]
    }
    assert from_report == from_chart
    assert len(from_report) > 300


def test_shift_report_for_another_game_is_refused():
    page = (FIXTURES / "shift_report_2026020510_home.html").read_bytes()
    report = shift_reports.Payload.model_validate_json(shift_reports.to_json(page))
    with pytest.raises(ValueError, match="got game 0510"):
        report.check("2026020511-home")


def test_shift_report_urls():
    assert shift_reports.url("2025030132-away") == (
        "https://www.nhl.com/scores/htmlreports/20252026/TV030132.HTM"
    )


def test_roster_groups_and_localized_names():
    roster = load("roster")
    assert {"forwards", "defensemen", "goalies"} <= roster.keys()
    player = roster["forwards"][0]
    assert {"id", "positionCode", "shootsCatches", "birthDate"} <= player.keys()
    assert "default" in player["firstName"]


def test_player_landing_fields():
    player = load("player")
    for field in ("playerId", "position", "shootsCatches", "birthDate", "currentTeamId"):
        assert field in player


def test_standings_one_row_per_team():
    rows = load("standings")["standings"]
    assert len(rows) == 32
    for field in ("teamAbbrev", "conferenceName", "divisionName", "date", "seasonId"):
        assert field in rows[0]


def test_loader_models_accept_the_real_responses():
    week = schedule.Payload.model_validate(load("schedule"))
    loadable = {game.id for day in week.gameWeek for game in day.games if game.is_loadable}
    assert 2026020510 in loadable
    for endpoint in (play_by_play, boxscore, shifts):
        endpoint.Payload.model_validate(load(endpoint.TABLE)).check(2026020510)
    players.Payload.model_validate(load("player")).check(8478891)
    rosters.Payload.model_validate(load("roster")).check("DET-20262027")
    table = standings.Payload.model_validate(load("standings"))
    assert "DET-20262027" in {
        rosters.key(team.teamAbbrev.default, team.seasonId) for team in table.standings
    }
