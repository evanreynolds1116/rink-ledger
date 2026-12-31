"""Turn a structured request into a MetricFlow query and run it.

A caller can only name metrics and fields that dbt defines. MetricFlow writes the SQL, and
it runs on a read-only connection. No text from the caller is ever used as SQL.
"""

import datetime as dt
import json
import os
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal, Protocol

import duckdb
from pydantic import BaseModel, ConfigDict, Field

REPO = Path(__file__).resolve().parent.parent
MANIFEST = REPO / "dbt/target/semantic_manifest.json"
ENTITIES = {"player", "team"}
TIME_GRAINS = {"metric_time__day", "metric_time__week", "metric_time__month"}
# Usable, but they only repeat another field or make no sense in an answer.
HIDDEN_FIELDS = re.compile(r"__valid_(from|to)$|__game_date$|__rink_[xy]$|__is_5v5$|__.+__")

Value = str | int | float | bool
Row = dict[str, Any]


class QueryError(ValueError):
    """A request that cannot be answered, worded so the caller can fix it."""


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str = Field(description="A field from list_metrics, e.g. player_game__position_code")
    op: Literal["=", "!=", ">", ">=", "<", "<=", "in"] = "="
    value: Value | list[Value] = Field(description="A value, or a list of values for `in`")


class Minimum(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str = Field(description="e.g. ice_time_minutes")
    at_least: float


class MetricQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metrics: list[str] = Field(min_length=1, max_length=8)
    group_by: list[str] = Field(default_factory=list, max_length=5)
    season: str = "current"
    game_type: Literal["regular_season", "playoffs", "all"] = "regular_season"
    five_on_five: bool = False
    filters: list[Filter] = Field(default_factory=list, max_length=8)
    minimums: list[Minimum] = Field(default_factory=list, max_length=3)
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    order_by: str | None = None
    order: Literal["highest", "lowest"] = "highest"
    limit: int = Field(default=10, ge=1, le=50)


class MetricLayer(Protocol):
    """What this module needs from MetricFlow. Tests pass a stand-in."""

    def metrics(self) -> dict[str, str]: ...
    def fields(self, metrics: Sequence[str]) -> set[str]: ...
    def sql(self, metrics: list[str], group_by: list[str], where: list[str]) -> str: ...


class MetricFlowLayer:
    def __init__(self) -> None:
        os.environ["DBT_PROJECT_DIR"] = os.environ["DBT_PROFILES_DIR"] = str(REPO / "dbt")
        # MetricFlow only writes SQL here, so it gets an empty database. Given the real one,
        # it would hold it open for writing and block `dbt build`.
        os.environ["DBT_TARGET"] = "dev"
        os.environ["RINK_DUCKDB_PATH"] = ":memory:"

        from dbt_metricflow.cli.cli_configuration import CLIConfiguration

        config = CLIConfiguration()
        config.setup(
            dbt_profiles_path=REPO / "dbt",
            dbt_project_path=REPO / "dbt",
            configure_file_logging=False,
        )
        self._engine = config.mf

    def metrics(self) -> dict[str, str]:
        return {
            m.name: " ".join((m.description or "").split())
            for m in self._engine.list_metrics(include_dimensions=False)
        }

    def fields(self, metrics: Sequence[str]) -> set[str]:
        dimensions = self._engine.simple_dimensions_for_metrics(
            list(metrics), without_any_property=()
        )
        entities = self._engine.entities_for_metrics(list(metrics))
        return {d.granularity_free_dunder_name for d in dimensions} | {e.name for e in entities}

    def sql(self, metrics: list[str], group_by: list[str], where: list[str]) -> str:
        from metricflow.engine.metricflow_engine import MetricFlowQueryRequest

        request = MetricFlowQueryRequest.create(
            metric_names=metrics, group_by_names=group_by, where_constraints=where
        )
        return self._engine.explain(request).sql_statement.sql


def run_read_only(path: str) -> Callable[[str], list[Row]]:
    """A function that runs SQL, opening the file only while each query runs."""
    # The SQL names the database that dbt compiled with, whatever this file is called.
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    database = manifest["semantic_models"][0]["node_relation"]["database"]

    def run(sql: str) -> list[Row]:
        with duckdb.connect() as connection:
            try:
                file = path.replace("'", "''")
                connection.execute(f"attach '{file}' as \"{database}\" (read_only)")
            except duckdb.IOException as error:
                raise QueryError(
                    "The database cannot be opened. It may be missing, or a load or a dbt "
                    "build may be writing to it. Try again when that finishes."
                ) from error
            connection.execute(f'use "{database}"')
            connection.execute("set enable_external_access = false")
            connection.execute("set lock_configuration = true")
            cursor = connection.execute(sql)
            names = [column[0] for column in cursor.description]
            return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    return run


class Metrics:
    def __init__(self, layer: MetricLayer, run: Callable[[str], list[Row]]) -> None:
        self._layer = layer
        self._run = run
        self._descriptions = layer.metrics()

    # What can be asked

    def catalog(self) -> dict[str, Any]:
        """Metrics listed together when they share the same fields."""
        groups: dict[tuple[str, ...], dict[str, str]] = {}
        for name, description in sorted(self._descriptions.items()):
            fields = self._layer.fields([name])
            shown = {f for f in fields if not HIDDEN_FIELDS.search(f) and "__" in f}
            shown |= (fields & ENTITIES) | TIME_GRAINS
            if self._strength_field(fields):
                shown.add("(five_on_five can be used)")
            groups.setdefault(tuple(sorted(shown)), {})[name] = description
        return {
            "seasons": self._seasons(),
            "metric_groups": [
                {"metrics": metrics, "fields": list(fields)} for fields, metrics in groups.items()
            ],
        }

    def find_values(self, metric: str, field: str, contains: str = "") -> list[str]:
        """The values a field takes, to get the exact spelling for a filter."""
        self._check_metrics([metric])
        self._check_fields([field], self._layer.fields([metric]), [metric])
        rows = self._run(self._layer.sql([metric], [field], []))
        values = {str(row[field]) for row in rows if row[field] is not None}
        return sorted(value for value in values if contains.lower() in value.lower())

    # Answering

    def query(self, query: MetricQuery) -> dict[str, Any]:
        self._check_metrics([*query.metrics, *(m.metric for m in query.minimums)])
        metrics = list(dict.fromkeys(query.metrics))
        season = self._season(query.season)
        group_by = list(dict.fromkeys(query.group_by))
        # Two players can share a name, so a name alone would add them together.
        if "player__player_name" in group_by and "player" not in group_by:
            group_by.insert(0, "player")

        fields = self._layer.fields(metrics)
        self._check_fields(group_by, fields, metrics)
        where = self._where(query, season, fields, metrics)
        rows = self._run(self._layer.sql(metrics, group_by, where))

        notes: list[str] = []
        for minimum in query.minimums:
            rows = self._apply_minimum(minimum, query, season, group_by, rows, notes)

        order_by = query.order_by or metrics[0]
        columns = [*group_by, *metrics, *(m.metric for m in query.minimums)]
        if order_by not in columns:
            raise QueryError(f"order_by must be one of the columns: {', '.join(columns)}.")
        rows.sort(key=lambda row: [str(row[g]) for g in group_by])
        blank = [row for row in rows if row[order_by] is None]
        filled = [row for row in rows if row[order_by] is not None]
        filled.sort(key=lambda row: row[order_by], reverse=query.order == "highest")
        if blank:
            notes.append(f"{len(blank)} rows have no {order_by}, so they are listed last.")

        return {
            "season": season or "all seasons",
            "game_type": query.game_type,
            "strength": "5v5" if query.five_on_five else "all strengths",
            "data_through": self._data_through(season),
            "sorted_by": f"{order_by}, {query.order} first",
            "rows_in_total": len(rows),
            "rows": [
                {column: _plain(row[column]) for column in dict.fromkeys(columns)}
                for row in [*filled, *blank][: query.limit]
            ],
            "definitions": {name: self._descriptions[name] for name in columns[len(group_by) :]},
            "notes": notes,
            "metricflow_query": {"metrics": metrics, "group_by": group_by, "where": where},
        }

    def _apply_minimum(
        self,
        minimum: Minimum,
        query: MetricQuery,
        season: str | None,
        group_by: list[str],
        rows: list[Row],
        notes: list[str],
    ) -> list[Row]:
        """Keep rows that reach the minimum, counted over the same games as the answer.

        MetricFlow's own metric filter ignores the query's other filters, so it would count
        playoff minutes towards a regular season minimum.
        """
        if not group_by:
            raise QueryError("A minimum needs a group_by, such as player__player_name.")
        name = minimum.metric
        fields = self._layer.fields([name])
        self._check_fields(group_by, fields, [name])
        if query.five_on_five and not self._strength_field(fields):
            query = query.model_copy(update={"five_on_five": False})
            notes.append(f"The {name} minimum counts all strengths, because it has no 5v5 filter.")
        where = self._where(query, season, fields, [name])
        found = self._run(self._layer.sql([name], group_by, where))
        amounts = {tuple(row[g] for g in group_by): row[name] for row in found}

        kept = []
        for row in rows:
            amount = amounts.get(tuple(row[g] for g in group_by))
            if amount is not None and amount >= minimum.at_least:
                kept.append({**row, name: amount})
        return kept

    # Checking names and building filters

    def _check_metrics(self, names: Sequence[str]) -> None:
        unknown = [name for name in names if name not in self._descriptions]
        if unknown:
            raise QueryError(
                f"No metric named {', '.join(unknown)}. Use list_metrics to see them all. "
                "If none fits, the question cannot be answered here."
            )

    def _check_fields(self, names: Sequence[str], fields: set[str], metrics: list[str]) -> None:
        usable = {f for f in fields if "__" in f and not HIDDEN_FIELDS.search(f)}
        usable |= (fields & ENTITIES) | TIME_GRAINS
        unknown = [name for name in names if name not in usable]
        if unknown:
            raise QueryError(
                f"{', '.join(unknown)} cannot be used with {', '.join(metrics)}. "
                f"These can: {', '.join(sorted(usable))}."
            )

    @staticmethod
    def _strength_field(fields: set[str]) -> str | None:
        return next(
            (f for f in sorted(fields) if f.endswith("__is_5v5") and f.count("__") == 1), None
        )

    def _where(
        self, query: MetricQuery, season: str | None, fields: set[str], metrics: list[str]
    ) -> list[str]:
        where = []
        if season:
            where.append(f"{{{{ Dimension('game__season_id') }}}} = {season.replace('-', '20')}")
        if query.game_type != "all":
            where.append(f"{{{{ Dimension('game__game_type') }}}} = '{query.game_type}'")
        if query.five_on_five:
            strength = self._strength_field(fields)
            if strength is None:
                raise QueryError(
                    f"There is no 5v5 filter for {', '.join(metrics)}. Skater, team and shot "
                    "metrics need separate queries. For 5v5 ice time and points, use "
                    "skater_minutes and skater_points."
                )
            where.append(f"{{{{ Dimension('{strength}') }}}} = true")
        for op, day in ((">=", query.start_date), ("<=", query.end_date)):
            if day:
                where.append(f"{{{{ TimeDimension('metric_time', 'day') }}}} {op} '{day}'")
        for item in query.filters:
            if item.field in ENTITIES or item.field in TIME_GRAINS:
                raise QueryError(f"Filter on a named field instead of {item.field}.")
            self._check_fields([item.field], fields, metrics)
            where.append(f"{{{{ Dimension('{item.field}') }}}} {item.op} {_literal(item)}")
        return where

    def _seasons(self) -> list[Row]:
        rows = self._run(
            "select season_id, max(game_date) as games_through from core.dim_game "
            "where is_finished group by season_id order by season_id"
        )
        if not rows:
            raise QueryError("The database has no finished games yet.")
        return [
            {
                "season": f"{str(row['season_id'])[:4]}-{str(row['season_id'])[6:]}",
                "games_through": row["games_through"].isoformat(),
            }
            for row in rows
        ]

    def _data_through(self, season: str | None) -> str:
        return max(
            row["games_through"] for row in self._seasons() if season in (None, row["season"])
        )

    def _season(self, asked: str) -> str | None:
        """The season as 2026-27, or None for all of them."""
        if asked == "all":
            return None
        known = [row["season"] for row in self._seasons()]
        if asked == "current":
            return known[-1]
        if asked not in known:
            raise QueryError(f"Season must be current, all, or one of: {', '.join(known)}.")
        return asked


def _literal(item: Filter) -> str:
    """A filter value as a SQL literal. Braces would start a MetricFlow template."""
    if (item.op == "in") != isinstance(item.value, list):
        raise QueryError("Use a list of values with `in`, and a single value otherwise.")
    values = item.value if isinstance(item.value, list) else [item.value]
    if not values:
        raise QueryError("`in` needs at least one value.")
    literals = []
    for value in values:
        if isinstance(value, str):
            if not re.fullmatch(r"[^{}%\\\x00-\x1f]{1,100}", value):
                raise QueryError(f"{value!r} is not a usable filter value.")
            literals.append("'" + value.replace("'", "''") + "'")
        else:
            literals.append(str(value).lower())
    return f"({', '.join(literals)})" if item.op == "in" else literals[0]


def _plain(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    return value.isoformat() if isinstance(value, dt.date) else value
