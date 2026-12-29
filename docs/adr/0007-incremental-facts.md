# ADR 0007: How the event facts load incrementally

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. This changes the original
  plan, which merged on `event_id`.

## Context

`fct_events` and `fct_shot_attempts` are too large to rebuild every night. A game's
play-by-play can change after it is first loaded, and the loader then stores a new
version of the whole game (ADR 0002). A new version can change events, add them or
remove them.

## Options

| Option | For | Against |
| --- | --- | --- |
| Merge on `event_id` (the original plan) | Common pattern | An event removed by a correction is never deleted, so it is counted forever |
| **Replace each changed game** | The result always equals a full rebuild | Rewrites about 300 rows per changed game |
| Rebuild everything | Simplest | Slower every season |

## Decision

Use dbt's `delete+insert` strategy with `game_id` as the key. A run picks up games
whose latest version was loaded after the newest one in the table, deletes all their
rows, and inserts the new ones.

`event_id` is still the primary key, and is tested as unique.

## Consequences

- dbt's `unique_key` setting is `game_id`, which is not unique in these tables. Here
  it only means "delete these games first".
- Changing a column or a rule upstream does not touch rows already loaded. Run
  `dbt build --full-refresh` after such a change. `on_schema_change: fail` stops the
  build when columns change, but it cannot detect a changed rule.
