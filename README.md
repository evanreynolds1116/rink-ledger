# Rink Ledger

Four seasons of NHL play-by-play, shifts and rosters, turned into a tested Kimball
warehouse with dbt. Hockey metrics are defined once in a semantic layer, and a dashboard
and an AI demo both read from it. It is a portfolio project for analytics engineering, so
every design choice is written down.

**[Open the dashboard](https://rink-ledger-fuhpayhmfcrohuxvso6szc.streamlit.app/)** ·
**[Browse the models and lineage](https://evanreynolds1116.github.io/rink-ledger/)** ·
**[What each metric means](docs/metrics.md)** ·
**[Design decisions](docs/adr/)** ·
**[Ask it a question](#ask-in-plain-english)**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/shot-map-dark.png">
  <img src="docs/images/shot-map-light.png" alt="The dashboard's shot map. Unblocked 5v5 shots score most often from close in front of the net.">
</picture>

| Loaded so far | |
| --- | --- |
| Games | 4,817, from October 2023 through December 28, 2026 |
| Events | 1.5 million, including 574,000 shot attempts |
| Player shifts | 3.6 million |
| dbt | 32 models, 462 tests, 52 metrics |

> **Status:** everything below is built and live. A [nightly run](#the-hosted-copy) keeps a
> hosted copy of the warehouse and the dashboard up to date. The [plan](docs/PLAN.md) tracks what is left.

## Architecture

```mermaid
flowchart TB
    api["NHL web API<br/>and shift reports"] -->|"Python loader"| raw[("Raw JSON<br/>every version kept")]
    subgraph dbt ["DuckDB, built and tested by dbt"]
        raw --> staging["Staging<br/>typed, renamed, latest version"]
        staging --> intermediate["Intermediate<br/>strength, players on ice, xG"]
        staging --> snapshots["Snapshots<br/>rosters, goal credits"]
        intermediate --> marts["Marts<br/>facts and dimensions"]
        staging --> marts
        snapshots --> marts
    end
    marts --> metrics["MetricFlow<br/>each metric defined once"]
    metrics -->|"saved results"| dashboard["Streamlit dashboard"]
    metrics -->|"live queries"| ai["MCP server<br/>for AI assistants"]
```

Python only fetches and stores; all the logic is in dbt. GitHub Actions checks every pull
request by building the changed models on a real saved game, so it needs no network access
to the NHL and no database password.

**Tools:** DuckDB · dbt Core · MetricFlow · Python 3.12, with httpx, pydantic and uv ·
Streamlit · SQLFluff · GitHub Actions.

## Design decisions worth a look

Each one links to a short record of the options and why this one won.

| Decision | Why |
| --- | --- |
| [Facts replace whole games](docs/adr/0007-incremental-facts.md) instead of merging events | A league correction can remove an event. A merge would keep counting it forever |
| [Line changes have a tie-break rule](docs/adr/0009-shift-boundaries.md): faceoffs count players coming on, everything else counts players going off | Shifts often end in the same second as an event, and on-ice stats depend on who counts |
| [A second source fills bad shift data](docs/adr/0012-shift-reports.md) | 487 games had missing or wrong shift charts. The league's printed reports had the right ones |
| [Team history comes from games and rosters](docs/adr/0010-player-team-history.md) | Past rosters leave out traded players, but every boxscore lists who dressed |
| [One row per team id, not per franchise](docs/adr/0005-team-dimension-grain.md) | Arizona became Utah in the middle of the data, and each season should keep its own name |
| [Expected goals is a small logistic regression, scored in SQL](docs/adr/0015-xg-model.md) | Anyone can read it, and it was tested on a season it never trained on |
| [The AI never writes SQL](docs/adr/0019-ai-demo.md) | It picks from defined metrics, so its numbers mean the same as the dashboard's |

## Can the numbers be trusted?

The warehouse rebuilds what the league publishes from raw events, then compares. Across
all 4,817 games:

| Rebuilt from events and shifts | Against the league's own figure |
| --- | --- |
| Goals | Equal for every team in every game |
| Shots on goal | Equal for every team in every game |
| Ice time | Within 5 seconds for all 192,659 player-games |
| Power-play and shorthanded time, from who was on the ice | Equal to the second for all 288 skaters in the 8 games checked |
| Plus/minus, from who was on the ice | Equal for 99.94% of 173,393 skater-games |
| Expected goals, on the 2026-27 season held out of training | 3,666 expected, 3,674 scored. Within 6 feet of the net, 308 and 315 |

The boxscore has no shot attempts (Corsi), so those are compared with
[MoneyPuck.com](https://moneypuck.com/data.htm) instead. Over four regular seasons the two
differ by 134 of about 541,000, or 0.025%, and by at most 5 for one team in a season. In the 247
games checked one by one, all but one missing attempt was a penalty shot, which we leave out on
purpose ([ADR 0024](docs/adr/0024-shot-attempt-check.md)).

**Known limits**

- MoneyPuck probably starts from the same play-by-play, so that check covers how attempts are
  counted, not whether the league recorded every one.
- Expected goals is a little high for sharp angles, and knows nothing about the shooter,
  the goalie or the pass before the shot.
- Takeaways drop by about a third after 2023-24, probably because the league changed how it
  records them. Do not compare them across that line.

## What I would do next

1. **Better expected goals from sharp angles,** where it runs high.
2. **A cloud warehouse target,** to compare the same models on BigQuery or Redshift.

## Run it locally

```sh
uv sync                              # Python, dbt, dashboard and lint tooling
uv run pytest                        # saved files only, no network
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
[docs/adr/0016-nightly-run.md](docs/adr/0016-nightly-run.md). Then it commits the
dashboard's new data ([ADR 0020](docs/adr/0020-dashboard-refresh.md)). To set up your own, load and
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

**[Open it here](https://rink-ledger-fuhpayhmfcrohuxvso6szc.streamlit.app/).** If nobody has visited for 12 hours, it asks you to wake it, which
takes a moment.

Five pages in Streamlit: a shot map, 5v5 team trends, team rosters, player cards and the shot
funnel. Every number comes from the metrics above
([ADR 0018](docs/adr/0018-dashboard-tool.md)), and rosters come through the same layer
([ADR 0023](docs/adr/0023-current-rosters.md)).

To run it yourself:

```sh
uv run streamlit run dashboard/app.py
```

It reads small files saved in `dashboard/data`, so it runs without the warehouse. The
nightly run refreshes them. To do it by hand after a build, set `RINK_DUCKDB_PATH` to your
database and run `uv run python dashboard/export.py`.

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

The expected goals model was improved later that day
([ADR 0022](docs/adr/0022-xg-inside-the-crease.md)), so the first and third answers now come out
slightly different: K'Andre Miller leads with 62.2%, and Cutter Gauthier with +14.9.

`uv run pytest ai_demo` checks these requests against plain SQL on whatever data is loaded.
It does not call a model, so read the wording of an answer with the usual care.
