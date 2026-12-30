# Rink Ledger

NHL play-by-play, shift and roster data turned into a tested Kimball warehouse
with dbt, a semantic layer and a dashboard. A portfolio project for analytics
engineering: every design choice is written down in [docs/adr/](docs/adr/).

**[Browse the models and lineage graph](https://evanreynolds1116.github.io/rink-ledger/)**
(dbt docs, updated on every merge to `main`).

> Status: Phase 1 (games, events and shots) is done. Phase 2 (shifts, players and expected
> goals) is under way. See [docs/PLAN.md](docs/PLAN.md).

## Stack

DuckDB (MotherDuck for the hosted copy) · dbt Core + dbt-duckdb · Python 3.12
with httpx and pydantic, packaged with uv · SQLFluff · GitHub Actions.

## Run it locally

```sh
uv sync                              # Python, dbt and lint tooling
uv run pytest                        # ingestion tests, fixtures only, no network
uv run python ingest/scripts/load_fixtures.py   # one real game, no network
uv run dbt deps --project-dir dbt --profiles-dir dbt
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run sqlfluff lint dbt/models dbt/tests
```

To use real data instead, delete `rink_ledger.duckdb` if you loaded the fixtures,
then load from the NHL API (about one request per second):

```sh
uv run rink load --date 2026-12-28   # that day, the 7 days before it, and today's rosters
uv run rink load --season 20252026   # a full season: about 4,200 requests, 75 minutes or more
```

Building four seasons takes about 4 GB of free memory and under a minute.

A season load can be stopped and run again; it continues where it left off. Both
commands write to `rink_ledger.duckdb`, or to `RINK_DUCKDB_PATH` if it is set. How
raw data is versioned is explained in
[docs/adr/0002-raw-load-rules.md](docs/adr/0002-raw-load-rules.md). Rules for shifts,
rosters and players are in
[docs/adr/0008-shifts-rosters-and-players.md](docs/adr/0008-shifts-rosters-and-players.md).
The first load also pulls a bio for every player it meets, one request each.

## The hosted copy

[nightly.yml](.github/workflows/nightly.yml) updates a copy on MotherDuck every morning. It
builds on GitHub's runner and pushes only if every test passes; the reasons are in
[docs/adr/0016-nightly-run.md](docs/adr/0016-nightly-run.md). To set up your own, load and
build locally first, then create a MotherDuck access token and:

```sh
export MOTHERDUCK_TOKEN=...          # only in your own terminal; never commit it
uv run rink push all                 # the first copy: raw data, snapshots, finished tables
gh secret set MOTHERDUCK_TOKEN       # asks for the token, so the workflow can use it
gh workflow run nightly.yml          # try it now instead of waiting for the morning
```

After that, the hosted copy has the lasting history. To work on it locally, move
`rink_ledger.duckdb` away and run `uv run rink pull`, then `dbt build`.

## Data source

The NHL's public, undocumented web API (`api-web.nhle.com`, `api.nhle.com/stats`).
It has no official support. What each endpoint actually returns is recorded in
[docs/adr/0001-source-endpoints.md](docs/adr/0001-source-endpoints.md), with saved
sample responses in [ingest/tests/fixtures/](ingest/tests/fixtures/).

## Metrics

Hockey metrics such as CF%, xGF% and PDO are defined once with MetricFlow, so every
number means the same thing everywhere. [docs/metrics.md](docs/metrics.md) explains each
one and its caveats. After a build, from the repo root:

```sh
export DBT_PROJECT_DIR=dbt DBT_PROFILES_DIR=dbt
uv run mf query --saved-query team_5v5_shares --limit 10
```

On Windows, also set `PYTHONUTF8=1`, or `mf` stops when it prints an emoji.

## Dashboard

Four pages in Streamlit: a shot map, 5v5 team trends, player cards and the shot funnel.
Every number comes from the metrics above ([ADR 0018](docs/adr/0018-dashboard-tool.md)).

```sh
uv run streamlit run dashboard/app.py
```

It reads small files saved in `dashboard/data`, so it runs without the warehouse. To
refresh them after a build, set `RINK_DUCKDB_PATH` to your database and run
`uv run python dashboard/export.py`.

## Ask in plain English

An MCP server lets an AI assistant answer hockey questions from the same metrics. The
assistant picks metrics and filters; it never writes SQL, and it cannot change the data
([ADR 0019](docs/adr/0019-ai-demo.md)). With [Claude Code](https://code.claude.com/docs)
installed and signed in, after a build, from the repo root:

```sh
claude -p "Best 5v5 xGF% among defensemen with 500+ minutes this season?" \
  --mcp-config ai_demo/mcp.json --strict-mcp-config \
  --tools "" --allowedTools mcp__rink-metrics
```

`--tools ""` turns off everything except the metrics. Any other assistant that supports
MCP can use the server too, with the settings in `ai_demo/mcp.json`.

Three questions, and what Claude answered on 2026-12-30, for the 2026-27 regular season
through December 28:

| Question | Metric request it made | Answer |
| --- | --- | --- |
| Best 5v5 xGF% among defensemen with 500+ minutes this season? | `expected_goals_for_pct` by player, 5v5, position D, `ice_time_minutes` at least 500 | K'Andre Miller 61.9%, Shayne Gostisbehere 61.7%, Sean Walker 60.7%, of 152 who qualify |
| Which team's shot funnel drops most between unblocked and on goal? | `on_goal_rate` by team, lowest first | Chicago Blackhawks: 61.7% of unblocked attempts were on goal. Then Utah 62.9%, Edmonton 63.8% |
| Which skaters have beaten their expected goals by the most this season? | `goals_above_expected` by player | Cutter Gauthier +14.8 (31 goals from 16.2 xG), Connor McDavid +9.5, Leon Draisaitl +9.3 |

`uv run pytest ai_demo` checks these requests against plain SQL on whatever data is loaded.
It does not call a model, so read the wording of an answer with the usual care.
