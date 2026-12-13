# Rink Ledger

NHL play-by-play, shift and roster data turned into a tested Kimball warehouse
with dbt, a semantic layer and a dashboard. A portfolio project for analytics
engineering: every design choice is written down in [docs/adr/](docs/adr/).

> Status: Phase 0 (scaffold and source verification). See [docs/PLAN.md](docs/PLAN.md).

## Stack

DuckDB (MotherDuck for the hosted copy) · dbt Core + dbt-duckdb · Python 3.12
with httpx and pydantic, packaged with uv · SQLFluff · GitHub Actions.

## Run it locally

```sh
uv sync                              # Python, dbt and lint tooling
uv run pytest                        # ingestion tests, fixtures only, no network
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run sqlfluff lint dbt/models
```

`rink load --season 20252026` arrives in Phase 1.

## Data source

The NHL's public, undocumented web API (`api-web.nhle.com`, `api.nhle.com/stats`).
It has no official support. What each endpoint actually returns is recorded in
[docs/adr/0001-source-endpoints.md](docs/adr/0001-source-endpoints.md), with saved
sample responses in [ingest/tests/fixtures/](ingest/tests/fixtures/).
