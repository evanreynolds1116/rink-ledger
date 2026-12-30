"""Requests are checked and filtered correctly. MetricFlow and the database are stand-ins."""

import datetime as dt

import pytest
from metric_queries import Filter, MetricQuery, Metrics, Minimum, QueryError

GAME = {"game__season_id", "game__game_type", "player", "player__player_name"}
FIELDS = {
    "xgf": GAME
    | {"player_game__position_code", "strength__is_5v5", "player_game__game__game_type"},
    "minutes": GAME | {"player_game__position_code"},
    "shots": GAME | {"shot__shot_type", "shot__is_5v5"},
}
SEASONS = [
    {"season_id": 20252026, "games_through": dt.date(2026, 6, 14)},
    {"season_id": 20262027, "games_through": dt.date(2026, 12, 28)},
]


class FakeLayer:
    """Returns the request itself as the "SQL", so tests can see what would run."""

    def metrics(self):
        return {name: f"About {name}." for name in FIELDS}

    def fields(self, metrics):
        return set.intersection(*(FIELDS[name] for name in metrics))

    def sql(self, metrics, group_by, where):
        return (tuple(metrics), tuple(group_by), tuple(where))


class FakeDatabase:
    def __init__(self, **rows):
        self.rows, self.ran = rows, []

    def __call__(self, sql):
        if isinstance(sql, str):
            return [dict(row) for row in SEASONS]
        self.ran.append(sql)
        return [dict(row) for row in self.rows.get(sql[0][0], [])]


def skaters(metric, **values):
    return [
        {"player": number, "player__player_name": name, metric: value}
        for number, (name, value) in enumerate(values.items())
    ]


def ask(database=None, **query):
    database = database or FakeDatabase()
    return Metrics(FakeLayer(), database).query(MetricQuery(**query)), database.ran


def where(**query):
    return ask(metrics=["xgf"], **query)[1][0][2]


def test_defaults_to_the_current_regular_season():
    assert where() == (
        "{{ Dimension('game__season_id') }} = 20262027",
        "{{ Dimension('game__game_type') }} = 'regular_season'",
    )
    assert where(season="all", game_type="all") == ()


def test_builds_each_kind_of_filter():
    built = where(
        season="2025-26",
        five_on_five=True,
        start_date="2026-01-01",
        filters=[
            Filter(field="player__player_name", value="Ryan O'Reilly"),
            Filter(field="player_game__position_code", op="in", value=["C", "L"]),
        ],
    )
    assert built == (
        "{{ Dimension('game__season_id') }} = 20252026",
        "{{ Dimension('game__game_type') }} = 'regular_season'",
        "{{ Dimension('strength__is_5v5') }} = true",
        "{{ TimeDimension('metric_time', 'day') }} >= '2026-01-01'",
        "{{ Dimension('player__player_name') }} = 'Ryan O''Reilly'",
        "{{ Dimension('player_game__position_code') }} in ('C', 'L')",
    )


@pytest.mark.parametrize(
    "value", ["{{ Metric('xgf') }}", "{% set x = 1 %}", "back\\slash", "two\nlines", "", []]
)
def test_refuses_values_that_could_change_the_query(value):
    op = "in" if isinstance(value, list) else "="
    with pytest.raises(QueryError):
        where(filters=[Filter(field="player__player_name", op=op, value=value)])


def test_quotes_stay_inside_the_value():
    built = where(filters=[Filter(field="player__player_name", value="x' or '1'='1")])
    assert built[-1] == "{{ Dimension('player__player_name') }} = 'x'' or ''1''=''1'"


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ({"metrics": ["hits"]}, "No metric named hits"),
        ({"metrics": ["xgf"], "group_by": ["shot__shot_type"]}, "cannot be used with xgf"),
        ({"metrics": ["xgf"], "group_by": ["player_game__game__game_type"]}, "cannot be used"),
        ({"metrics": ["xgf"], "group_by": ["1; drop table x"]}, "cannot be used"),
        ({"metrics": ["xgf", "shots"], "five_on_five": True}, "no 5v5 filter"),
        ({"metrics": ["minutes"], "five_on_five": True}, "no 5v5 filter"),
        ({"metrics": ["xgf"], "season": "2019-20"}, "2025-26, 2026-27"),
        ({"metrics": ["xgf"], "order_by": "minutes"}, "order_by must be"),
        ({"metrics": ["xgf"], "minimums": [Minimum(metric="minutes", at_least=1)]}, "group_by"),
    ],
)
def test_explains_what_cannot_be_asked(query, message):
    with pytest.raises(QueryError, match=message):
        ask(**query)


def test_players_who_share_a_name_stay_apart():
    result, ran = ask(metrics=["xgf"], group_by=["player__player_name"])
    assert ran[0][1] == ("player", "player__player_name")


def test_minimum_counts_the_same_games_as_the_answer():
    database = FakeDatabase(
        xgf=skaters("xgf", ann=0.7, bo=0.6, cy=0.5), minutes=skaters("minutes", ann=20, bo=500)
    )
    result, ran = ask(
        database,
        metrics=["xgf"],
        group_by=["player__player_name"],
        five_on_five=True,
        minimums=[Minimum(metric="minutes", at_least=500)],
    )
    assert [(r["player__player_name"], r["minutes"]) for r in result["rows"]] == [("bo", 500)]
    assert result["rows_in_total"] == 1
    # Same season and game type, without the 5v5 filter that ice time does not have.
    assert ran[1][2] == ran[0][2][:2]
    assert "all strengths" in result["notes"][0]


def test_sorts_with_blanks_last_and_counts_rows_before_the_limit():
    database = FakeDatabase(xgf=skaters("xgf", ann=None, bo=0.61849, cy=0.4))
    names = {}
    for order in ("highest", "lowest"):
        result, _ = ask(database, metrics=["xgf"], group_by=["player"], order=order)
        names[order] = [row["player"] for row in result["rows"]]
    assert names == {"highest": [1, 2, 0], "lowest": [2, 1, 0]}

    result, _ = ask(database, metrics=["xgf"], group_by=["player"], limit=1)
    assert result["rows"] == [{"player": 1, "xgf": 0.6185}]
    assert result["rows_in_total"] == 3


def test_says_how_far_the_data_runs_for_the_season_asked():
    assert ask(metrics=["xgf"])[0]["data_through"] == "2026-12-28"
    assert ask(metrics=["xgf"], season="2025-26")[0]["data_through"] == "2026-06-14"


def test_catalog_hides_repeated_fields_and_marks_5v5():
    groups = Metrics(FakeLayer(), FakeDatabase()).catalog()["metric_groups"]
    fields = {name: group["fields"] for group in groups for name in group["metrics"]}
    assert "player_game__game__game_type" not in fields["xgf"]
    assert "(five_on_five can be used)" in fields["xgf"]
    assert "(five_on_five can be used)" not in fields["minutes"]
