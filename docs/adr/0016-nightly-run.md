# ADR 0016: The nightly run builds on GitHub and stores on MotherDuck

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. Changes the plan, which ran
  `dbt build` against MotherDuck.

## Context

The nightly run loads new games, rebuilds the warehouse and updates the hosted copy. Two
things must survive from one night to the next: raw data, which keeps every version of a
game (ADR 0002), and snapshots, which cannot be rebuilt (ADRs 0010 and 0013).

MotherDuck's free plan has 10 GB of storage and 10 compute hours a month, about 20 minutes
a night, on its smallest size only. MotherDuck describes that size as meant for ad-hoc and
read-only work, and recommends a paid one for dbt. Our build needs about 4 GB of memory,
and each of its 400-odd steps is a query, as is every row the loader saves.

GitHub's runners have 4 processors and 16 GB of memory, and are free for public
repositories.

## Options

| Option | For | Against |
| --- | --- | --- |
| Run dbt and the loader against MotherDuck | One place for everything; as planned | May not fit the free plan; failed tests leave bad tables in the hosted copy |
| **Build on the runner, store on MotherDuck** | Fits the free plan; only tested tables are published | Copies all raw data down each night |
| Build on the runner, store the file on GitHub | No other account | Nothing hosted to query; artifacts expire, and snapshots with them |

## Decision

Each night, on the runner:

1. `rink pull` copies raw data and snapshots into a new DuckDB file.
2. `rink load --date <yesterday>` loads new games, and the 7 days before again.
3. `rink push raw` adds the new raw rows, even if some requests failed.
4. `dbt build` builds and tests everything from scratch.
5. `rink push models` replaces the snapshots, `core` and `hockey`, in one transaction. It
   is only reached if every test passed.

**Copies refuse to lose history.** Raw rows are only ever added. A push stops if the hosted
copy has raw rows or snapshot rows that the local file does not, and a pull stops if the
local file has some of its own.

**Staging and intermediate models are not hosted.** The dashboard and semantic layer read
the finished tables.

**It runs at 11:17 UTC,** 5:17 a.m. Central in winter. GitHub's schedules are in UTC and
often late on the hour.

## Result

A full night was rehearsed on a laptop, with a second DuckDB file in place of MotherDuck:

| Step | Time | Result |
| --- | --- | --- |
| Pull | 10 s | 160 MB of raw data and all snapshots |
| Load 2026-12-28 and the 7 days before | 2 min 49 s | 7 new rows, 162 responses unchanged |
| Build | 51 s | 428 of 428 checks pass |
| Push | 7 s | no raw or snapshot row lost |

The connection to MotherDuck itself is not covered by this, or by CI. The first real run,
started by hand on 2026-12-30, covered it:

| Step | Time | Result |
| --- | --- | --- |
| Pull | 1 min 5 s | all raw data and snapshots |
| Load 2026-12-29 and the 7 days before | 3 min 7 s | 11 new games, 1 older game changed |
| Push raw data | 10 s | 46 new rows, and the load log |
| Build | 1 min 2 s | 465 of 465 checks pass |
| Push snapshots and finished tables | 23 s | 1,542,977 events, 3,644,959 shifts |

## Consequences

- Once it is live, the hosted copy has the lasting history. Before building locally, run
  `rink pull`. A local file with its own loads cannot be pulled into: delete it first.
- After a failed night the hosted tables stay as they were, a day old. The next night
  loads the same days again. GitHub emails whoever last edited the schedule.
- Starting from an empty file means every night is a full rebuild, so changed rules
  need no `--full-refresh` there.
- GitHub turns schedules off in public repositories after 60 days without activity.
- In the summer there are no new games, and the freshness check warns.
- The docs site still updates on merges to `main` only. Nothing in it changes overnight
  except row counts, and it is built from one sample game (Phase 1).
