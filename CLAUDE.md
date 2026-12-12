# CLAUDE.md — Rink Ledger

## Purpose
Portfolio project showing analytics engineering skills. Readability and
explained decisions matter as much as working code.

## How to work
- Work one phase at a time from docs/PLAN.md. Stop at the end of a phase and summarize.
- One branch and one small PR per task. PR description: what, why, how tested.
- Write the test before or with the model, never after.
- Run `dbt build --select <model>+` and check row counts and a sample of rows
  before calling a model done. Show the query results in the PR description.
- Never invent API fields. If a field is missing or renamed, stop and record it in an ADR.
- No network calls in tests; use fixtures in ingest/tests/fixtures/.

## SQL style
- CTEs, not subqueries. Import CTEs first, then logic, then a final select.
- Lowercase keywords, trailing commas, explicit column lists (no select *) past staging.
- Every model YAML has a description, a one-line grain statement and a tested primary key.
- Naming: stg_<source>__<entity>, int_<entity>__<verb>, dim_<entity>, fct_<entity>.

## Decisions need an ADR
Any grain choice, fact-vs-dimension call, or business rule (strength state,
shift boundaries, xG features) gets a short ADR in docs/adr/: context,
options, decision, consequences.

## Commands
- uv run rink load --season 20252026
- cd dbt && dbt build
- uv run pytest
- sqlfluff lint dbt/models
