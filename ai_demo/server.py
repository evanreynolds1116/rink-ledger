"""An MCP server that lets an AI assistant answer hockey questions from defined metrics.

    uv run python ai_demo/server.py

It speaks MCP over stdin and stdout, so an assistant starts it; see the README.
"""

import datetime as dt
import functools
import os
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from metric_queries import (
    MANIFEST,
    REPO,
    Filter,
    MetricFlowLayer,
    MetricQuery,
    Metrics,
    Minimum,
    QueryError,
    run_read_only,
)
from pydantic import Field, ValidationError

INSTRUCTIONS = """\
Answers questions about NHL games since 2023-24 from metrics defined in a dbt project.

- Take every number from query_metrics. Never estimate one, or fill one in from memory.
- Call list_metrics first. If no metric fits the question, say so instead of using a near miss.
- Say which season, game type and strength the answer covers, and the date the data runs
  through. Pass on any notes that come with the result.
- Metrics ending in _pct or _rate, and PDO, are fractions: 0.619 is 61.9%.
- "Best" needs a minimum, or a player with one shift can lead. If the question gives none,
  choose one and say which.
- Group players without a team field unless the question is about teams. A team field splits
  a traded player into rows that must each reach a minimum alone.
- Keep the answer short: the result and what it covers. Do not explain why a player or team
  ranks there, or say what is normal or likely, unless a query shows it.
"""
READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)

server = MCPServer("rink_metrics_mcp", instructions=INSTRUCTIONS, log_level="WARNING")
_lock = threading.Lock()


@functools.cache
def load_metrics() -> Metrics:
    """Load MetricFlow on the first question. It takes about five seconds."""
    path = os.environ.get("RINK_DUCKDB_PATH") or str(REPO / "rink_ledger.duckdb")
    if not MANIFEST.exists():
        raise QueryError("The metrics are not compiled yet. Run `uv run dbt build` first.")
    return Metrics(MetricFlowLayer(), run_read_only(path))


def answer(ask: Callable[[Metrics], Any]) -> Any:
    try:
        with _lock:
            return ask(load_metrics())
    except (QueryError, ValidationError) as error:
        raise ToolError(str(error)) from error


@server.tool(annotations=READ_ONLY)
def list_metrics() -> dict[str, Any]:
    """List every metric with its meaning, the fields it can be grouped or filtered by, and
    the seasons loaded. Metrics can share a query only if they share the fields it uses."""
    return answer(lambda metrics: metrics.catalog())


@server.tool(annotations=READ_ONLY)
def find_values(
    metric: Annotated[str, Field(description="A metric that has the field")],
    field: Annotated[str, Field(description="e.g. team__team_name or shot__shot_type")],
    contains: Annotated[str, Field(description="Part of the value, in any case")] = "",
) -> list[str]:
    """Look up the values of a field, to get the exact spelling before filtering on it."""
    return answer(lambda metrics: metrics.find_values(metric, field, contains)[:100])


@server.tool(annotations=READ_ONLY)
def query_metrics(
    metrics: Annotated[list[str], Field(description="Metric names from list_metrics")],
    group_by: Annotated[
        list[str], Field(description="Fields that make up a row, e.g. player__player_name")
    ] = [],  # noqa: B006
    season: Annotated[str, Field(description="current, all, or one such as 2025-26")] = "current",
    game_type: Literal["regular_season", "playoffs", "all"] = "regular_season",
    five_on_five: Annotated[bool, Field(description="Count only 5v5 play")] = False,
    filters: Annotated[list[Filter], Field(description="All must hold")] = [],  # noqa: B006
    minimums: Annotated[
        list[Minimum],
        Field(description="Keep rows that reach these, counted over the same games"),
    ] = [],  # noqa: B006
    start_date: dt.date | None = None,
    end_date: dt.date | None = None,
    order_by: Annotated[
        str | None, Field(description="A column to sort by; the first metric if left out")
    ] = None,
    order: Literal["highest", "lowest"] = "highest",
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
) -> dict[str, Any]:
    """Work out metrics from the warehouse, one row per combination of the group_by fields.

    Each result says what it covers, how many rows matched before the limit, and what the
    metrics mean."""
    query = dict(
        metrics=metrics,
        group_by=group_by,
        season=season,
        game_type=game_type,
        five_on_five=five_on_five,
        filters=filters,
        minimums=minimums,
        start_date=start_date,
        end_date=end_date,
        order_by=order_by,
        order=order,
        limit=limit,
    )
    return answer(lambda loaded: loaded.query(MetricQuery(**query)))


if __name__ == "__main__":
    server.run()
