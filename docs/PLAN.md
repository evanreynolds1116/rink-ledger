# NHL analytics engineering project — build plan

Dec 12, 2026 · @Evan Reynolds

## Overview

Build a public dbt project, working name **Rink Ledger**, that turns NHL play-by-play, shift and roster data into a tested Kimball warehouse with a semantic layer and a dashboard. It is a portfolio piece for Analytics Engineer roles, so every design choice should be visible and explained in the repo.

When it is done, the repo shows:

- Python ingestion from a public API into raw tables, loaded nightly
- dbt models in staging, intermediate and mart layers, with incremental models, snapshots, macros and tests
- A star schema with clear fact and dimension grains, documented in the dbt docs site
- Hockey metrics (Corsi, Fenwick, xG, PDO, per-60 rates) defined once in a semantic layer
- A dashboard and a small AI demo that answer questions through those metric definitions
- CI on every pull request and a scheduled production run

Out of scope: building a new expected-goals model from scratch (use a simple, documented one), betting or predictions, and real-time data during games.

## Stack and key decisions

The default stack costs nothing to run and needs no cloud account to start. Each choice can be swapped later without redesigning the models.

| Layer | Default | Why | Swap option |
| --- | --- | --- | --- |
| Warehouse | DuckDB file locally, MotherDuck free tier for the hosted copy | Free, fast, runs in CI with no credentials | BigQuery free tier, or Redshift Serverless for Redshift-specific roles |
| Transform | dbt Core with the dbt-duckdb adapter | Industry standard; matches the posting | dbt Cloud developer plan for scheduled jobs |
| Ingestion | Python 3.12, httpx, pydantic, uv for packaging | Typed, testable API pulls | dlt (data load tool) if raw loading gets complex |
| Semantic layer | dbt Semantic Layer spec with MetricFlow CLI | Metrics live next to models, in git | Omni or Looker if you get access |
| Dashboard | Streamlit ([ADR 0018](adr/0018-dashboard-tool.md)) | Pages as code, reviewable in PRs, free public hosting | Evidence or Omni |
| CI and scheduling | GitHub Actions | PR checks plus a nightly cron in one place | dbt Cloud jobs |
| SQL lint | SQLFluff with the dbt templater | Readable, consistent SQL | — |

Decisions:

- Warehouse: DuckDB locally and in CI, MotherDuck for the hosted copy. Keep `profiles.yml` portable so a BigQuery or Snowflake target can be added later.
- Seasons: backfill 2023-24, 2024-25 and 2025-26. The nightly job keeps the current 2026-27 season up to date.
- Repo: a new public GitHub repo named `rink-ledger`, created in Phase 0.

## Data sources and ingestion

The main source is the NHL's public but undocumented web API. It has no official support, so the first task is to confirm each endpoint still returns what is listed here (approximate, from memory) and save a sample response as a test fixture. Done in Phase 0: see [ADR 0001](adr/0001-source-endpoints.md) for what each endpoint actually returns.

| Data | Endpoint (verify first) | Raw table | Load pattern |
| --- | --- | --- | --- |
| Schedule and game IDs | `api-web.nhle.com/v1/schedule/{date}` | `raw.schedule` | Daily; each call returns 7 days, so backfills step a week at a time |
| Play-by-play events, including goal scoring credit | `api-web.nhle.com/v1/gamecenter/{game_id}/play-by-play` | `raw.play_by_play` | Each final game once, then re-pull for 7 days |
| Boxscore (player game stats; no scoring summary, see ADR 0001) | `api-web.nhle.com/v1/gamecenter/{game_id}/boxscore` | `raw.boxscore` | Same as play-by-play |
| Shift charts | `api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={game_id}` | `raw.shifts` | Same as play-by-play; some games have none (ADR 0008) |
| Shift reports | `www.nhl.com/scores/htmlreports/{season}/TH{game}.HTM` (home) and `TV` (away) | `raw.shift_reports` | Only games whose shift chart is missing or wrong (ADR 0012) |
| Team rosters | `api-web.nhle.com/v1/roster/{team}/{season}` | `raw.rosters` | Daily, all 32 teams, current season only (ADR 0008) |
| Player bios | `api-web.nhle.com/v1/player/{player_id}/landing` | `raw.players` | New player IDs only |
| Standings | `api-web.nhle.com/v1/standings/{date}` | `raw.standings` | Daily |

Ingestion rules:

- Store each response as JSON with `_loaded_at`, `_source_url` and a hash of the payload; never transform in Python.
- Re-pull finished games for 7 days, because the league corrects scoring credit after games. Keep every version, so dbt can see what changed.
- Throttle to about 1 request per second, retry with backoff, and log failures to `raw._load_log`.
- Backfills take a season or date range as CLI arguments: `rink load --season 20252026`.
- MoneyPuck's team game file is an outside check on shot attempts, run by hand ([ADR 0024](adr/0024-shot-attempt-check.md)).
- Optional later: MoneyPuck's free shot CSVs as a cross-check for xG. Free for non-commercial use with credit.

## Repo structure

One monorepo holds ingestion, dbt, the dashboard and docs, so a single PR can change a source and the models that read it.

```
rink-ledger/
  CLAUDE.md                 # working agreement for Claude Code (last section of this plan)
  README.md                 # pitch, architecture diagram, how to run, links to docs and dashboard
  pyproject.toml            # uv-managed; CLI entry point `rink`
  ingest/
    rink/
      cli.py                # rink load --season / --date / --backfill
      client.py             # httpx client, throttling, retries
      endpoints/            # one module per endpoint
      loaders.py            # write JSON + metadata into raw.* tables
    tests/
      fixtures/             # saved sample API responses
  dbt/
    dbt_project.yml
    profiles.yml            # reads env vars; dev = local DuckDB, prod = MotherDuck
    models/
      staging/nhl/          # stg_nhl__*.sql + _nhl__sources.yml + _nhl__models.yml
      intermediate/         # int_*.sql
      marts/core/           # dims and facts
      marts/hockey/         # player_game, team_game summaries
      semantic/             # headline metrics YAML
    snapshots/
    macros/
    seeds/                  # teams, event type map, xG coefficients
    tests/                  # singular data tests
    analyses/               # xg_model.ipynb, which trains the xG model
  dashboard/                # Streamlit app and the metric results it shows
  ai_demo/                  # MCP server that answers questions from the metrics
  docs/
    adr/                    # 0001-shot-attempt-grain.md, ...
    metrics.md              # plain-language metric glossary
  .github/workflows/
    ci.yml                  # on PR
    nightly.yml             # scheduled load + build
  .sqlfluff
  .pre-commit-config.yaml
```

## Data model

The warehouse is a Kimball star schema. Every model's YAML states its grain in one sentence, and its primary key has `unique` and `not_null` tests.

### Staging (views, one per raw table)

Rename to snake\_case, cast types, unnest JSON arrays, and dedupe to the latest load per natural key. No joins and no business logic. Models: `stg_nhl__games`, `stg_nhl__seasons`, `stg_nhl__events`, `stg_nhl__shifts`, `stg_nhl__shift_reports` (replaces missing or wrong shift charts; ADR 0012), `stg_nhl__rosters`, `stg_nhl__players`, `stg_nhl__standings`, `stg_nhl__boxscores` (final scores, to check events against), `stg_nhl__player_games` (each player's boxscore line), `stg_nhl__goal_credits` (one row per goal event with scorer, assists and goalie, from play-by-play; ADR 0001).

### Intermediate

| Model | Grain | What it solves |
| --- | --- | --- |
| `int_events__enriched` | One row per game event | Adds game seconds elapsed, score state, strength state (5v5, PP, SH, EN), and coordinates normalized to one attacking direction |
| `int_shifts__cleaned` | One row per player shift | Fixes overlapping and zero-length shifts; flags goalies |
| `int_events__players_on_ice` | One row per event × skater on ice | Range join of event time to shift start/end. Document the boundary rule (a shift ending at the second of a faceoff) in an ADR |
| `int_strength__timed` | One row per stretch between line changes | Counts skaters and goalies on each side, to time each strength (ADR 0021) |
| `int_ice_time__split` | One row per player per game per strength state | Splits ice time by strength, for 5v5 per-60 rates |
| `int_shots__features` | One row per unblocked shot | Distance, feet inside the crease, angle, shot type, rebound, quick follow-up and rush, the inputs to xG (ADR 0014, ADR 0022) |
| `int_shots__xg` | One row per unblocked shot | Simple, documented xG: logistic regression on distance, feet inside the crease, angle, shot type, rebound, quick follow-up, rush and power play, trained once in Python and applied in SQL from seeded coefficients (ADR 0015) |

### Marts: dimensions

| Model | Grain | Notes |
| --- | --- | --- |
| `dim_player` | One row per player per period of team membership (SCD2) | Built from games played and `snap_player_team` (ADR 0010); has `valid_from`, `valid_to`, `is_current`, and the team on the current roster (ADR 0023) |
| `dim_team` | One row per NHL team id | Includes franchise, conference and division (ADR 0005) |
| `dim_game` | One row per game | Season, game type, venue, final score, OT/SO flag |
| `dim_date` | One row per calendar date | Generated with a macro; season and week attributes |
| `dim_event_type` | One row per event type | From a seed; flags for Corsi, Fenwick and on-goal |

### Marts: facts

| Model | Grain | Materialization |
| --- | --- | --- |
| `fct_events` | One row per game event | Incremental, replaces each changed game (ADR 0007) |
| `fct_shot_attempts` | One row per shot attempt (goal, on goal, missed, blocked) | Incremental; carries xG and funnel stage |
| `fct_shifts` | One row per player shift | Incremental |
| `fct_player_game` | One row per player per game | Table; TOI, on-ice CF/CA, xGF/xGA, points |
| `fct_team_game` | One row per team per game | Table; feeds standings and team trends |
| `fct_scoring_changes` | One row per detected credit change | Built from `snap_goal_credits` (ADR 0013) |

### Snapshots

- `snap_player_team`: check strategy on roster data, captures trades, call-ups and waivers.
- `snap_goal_credits`: check strategy on goal scorer and assists (from `stg_nhl__goal_credits`), captures the league's after-the-fact credit changes.

### Macros

- `strength_state(home_skaters, away_skaters, ...)` returns `5v5`, `5v4` and similar labels.
- `normalize_coords(x, y, period, home_side)` flips coordinates so every team attacks the same way.
- `generate_dim_date(start, end)` builds the date dimension.

## Metrics and semantic layer

Each metric is defined once, in `models/semantic/` or next to the table it counts (ADR 0017), and explained in plain language in `docs/metrics.md`, with its caveats. The dashboard and the AI demo query only these definitions.

| Metric | Definition | Caveat to document |
| --- | --- | --- |
| Corsi For % (CF%) | Shot attempts for ÷ (for + against) while on ice | Score effects: trailing teams shoot more |
| Fenwick For % (FF%) | Unblocked attempts for ÷ (for + against) | Same as CF%; removes shot blocking |
| Expected goals % (xGF%) | xG for ÷ (xG for + xG against) | Only as good as the simple xG model |
| PDO | On-ice shooting % + on-ice save % | Regresses toward 1.000; mostly luck |
| Points per 60 | Points ÷ TOI seconds × 3,600, at 5v5 or all strengths (ADR 0021) | Noisy below about 200 minutes |
| Shot funnel conversion | Attempts → unblocked → on goal → goals, rate at each step | Blocks and misses are scorer-recorded, varies by arena |
| Goals above expected | Goals − xG | Small samples swing widely |

Semantic models: `shot_attempts` (on `fct_shot_attempts`), `player_games` (on `fct_player_game`), and `player_games_by_strength` and `team_games_by_strength`, which split those games into 5v5 and the rest (ADR 0017). Dimensions include strength state, season, game type, team and player. Default filters exclude shootouts; 5v5 is a saved filter, not a separate metric.

AI demo (phase 3, ADR 0019): a small MCP server through which an LLM answers natural-language questions only by calling MetricFlow queries. Examples to show in the README: "best 5v5 xGF% among defensemen with 500+ minutes this season" and "which team's shot funnel drops most between unblocked and on goal".

## Testing, CI and scheduling

No PR merges unless ingestion tests, `dbt build` and SQL lint all pass.

**Tests**

- Generic: `unique`, `not_null`, `relationships` and `accepted_values` on every key and enum column.
- dbt-utils and dbt-expectations for ranges: coordinates within the rink, TOI per player per game under 40 minutes, xG between 0 and 1.
- Singular tests that prove the hockey logic: goals in `fct_events` match the boxscore final score for every game; each team has at most 6 skaters on ice at any event; the funnel stages are monotonic (goals ≤ on goal ≤ unblocked ≤ attempts).
- dbt unit tests for `strength_state` and `normalize_coords` using small, hand-made inputs.
- pytest for ingestion, run against the saved fixtures with no network calls.
- Source freshness on `raw.play_by_play`: warn after 36 hours during the season.

**CI (`ci.yml`, on every PR)**

1. Install with uv; run ruff and pytest.
2. Run SQLFluff on changed models.
3. Load fixture data into a fresh DuckDB file.
4. `dbt build --select @state:modified` against the manifest published from `main`, falling back to a full build. The CI database starts empty, so `@` also builds what the changed models read from.
5. `mf validate-configs` for the semantic layer.
6. Post a short summary comment on the PR.

**Nightly (`nightly.yml`)**

At about 5 a.m. Central, on the GitHub runner: copy raw data and snapshots from MotherDuck, load yesterday's games and re-pull the last 7 days, run `dbt build`, and push the results back to MotherDuck if every test passed (ADR 0016). Then commit the dashboard's new data to `main`, which redeploys it (ADR 0020). The docs site updates on merges to `main`.

## Phases

Build in four phases. Each one ends in something that works on its own and could be shown in an interview. Give Claude Code one phase at a time and review before moving on.

### Phase 0: Scaffold and verify sources

- [x] Create the public GitHub repo rink-ledger, then the repo layout, uv project, dbt project, pre-commit, SQLFluff and `CLAUDE.md`
- [x] Hit each endpoint for one recent game; save responses as fixtures; note any field changes in `docs/adr/0001-source-endpoints.md`
- [x] Empty CI workflow that installs everything and runs green

Done when CI passes on an empty project and every endpoint has a fixture.

### Phase 1: Games, events and shots

- [x] Ingest schedule, play-by-play and boxscore for 2023-24 through 2025-26, plus the current season so far
- [x] Staging models with source tests and freshness
- [x] `int_events__enriched` with the `strength_state` and `normalize_coords` macros and their unit tests
- [x] `dim_game`, `dim_team`, `dim_date`, `dim_event_type`
- [x] Incremental `fct_events` and `fct_shot_attempts`, with funnel stage
- [x] Singular test: event goals match boxscore scores
- [x] Full CI as specified; dbt docs published to GitHub Pages

Done when a fresh clone can run `rink load --season ...` then `dbt build` with no failures, and the docs site shows the lineage graph.

### Phase 2: Shifts, players and history

- [x] Ingest shifts, rosters and player bios
- [x] `int_shifts__cleaned` and `int_events__players_on_ice`, with an ADR on the time-boundary rule
- [x] Snapshots `snap_player_team` and `snap_goal_credits`
- [x] `dim_player` (SCD2), `fct_shifts`, `fct_player_game`, `fct_team_game`, `fct_scoring_changes`
- [x] Simple xG model in `int_shots__xg`, with the training notebook in `analyses/`
- [x] Nightly workflow live against MotherDuck

Done when a traded player's games attach to the right team on each date, and at least one real scoring change shows up in `fct_scoring_changes`.

### Phase 3: Semantic layer, dashboard and AI demo

- [x] Semantic models and the metrics in the table above; `mf validate-configs` in CI
- [x] `docs/metrics.md` glossary
- [x] Streamlit dashboard (ADR 0018), built and then public: league shot map, team 5v5 trends, player cards, shot funnel by team. Team rosters added later (ADR 0023)
- [x] AI query demo through MetricFlow, with three worked examples in the README
- [x] README polish: architecture diagram, design decisions, what you would do next

Done when the dashboard is public, every number on it traces to a defined metric, and the demo answers the README examples correctly.

### Optional: Redshift variant

A branch or profile that runs the same models on Redshift Serverless, with sort and distribution keys on the big facts and a short write-up of the query-plan differences. Worth doing only if you're targeting Redshift shops.

## Working agreement for Claude Code

Copy this section into `CLAUDE.md` at the repo root. Commit this whole plan as `docs/PLAN.md`, then start each session with "Read docs/PLAN.md and CLAUDE.md, then do Phase N."

```markdown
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
```
