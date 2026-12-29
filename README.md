# Rink Ledger

NHL play-by-play, shift and roster data turned into a tested Kimball warehouse
with dbt, a semantic layer and a dashboard. A portfolio project for analytics
engineering: every design choice is written down in [docs/adr/](docs/adr/).

**[Browse the models and lineage graph](https://evanreynolds1116.github.io/rink-ledger/)**
(dbt docs, updated on every merge to `main`).

> Status: Phase 1 (games, events and shots) is done. Next: shifts and players. See [docs/PLAN.md](docs/PLAN.md).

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
uv run rink load --date 2026-12-28   # that day, plus a re-pull of the 7 days before it
uv run rink load --season 20252026   # a full season: about 2,800 requests, 50 minutes or more
```

Building four seasons takes about 4 GB of free memory and under a minute.

A season load can be stopped and run again; it continues where it left off. Both
commands write to `rink_ledger.duckdb`, or to `RINK_DUCKDB_PATH` if it is set. How
raw data is versioned is explained in
[docs/adr/0002-raw-load-rules.md](docs/adr/0002-raw-load-rules.md).

## Data source

The NHL's public, undocumented web API (`api-web.nhle.com`, `api.nhle.com/stats`).
It has no official support. What each endpoint actually returns is recorded in
[docs/adr/0001-source-endpoints.md](docs/adr/0001-source-endpoints.md), with saved
sample responses in [ingest/tests/fixtures/](ingest/tests/fixtures/).
