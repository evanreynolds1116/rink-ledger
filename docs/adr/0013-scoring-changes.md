# ADR 0013: How scoring changes are detected

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

The league sometimes changes who is credited with a goal or an assist after a game. The
loader pulls each game again for 7 days and stores a new version when something changed
(ADR 0002). `stg_nhl__goal_credits` shows only the latest version, so the earlier credit
has to be kept somewhere.

## Decisions

1. **`snap_goal_credits` keeps every version of a goal's credits.** It checks the scorer
   and both assists. Other corrections, such as a shot's location, make no new version.
2. **Shootout goals are left out.** They do not count in a player's totals.
3. **`fct_scoring_changes` has one row each time a goal's credits change,** with the
   players before and after. `change_type` is `scorer`, `assists` or
   `scorer_and_assists`. Two assists swapping order counts, because primary and
   secondary assists are separate here.
4. **`detected_at` is when we first loaded the change,** not when the league made it. The
   nightly run will put the two within about a day of each other.
5. **A goal that is removed is not a scoring change.** Its last snapshot row is closed,
   with `dbt_valid_to`.

## Consequences

- Changes made more than 7 days after a game are missed, unless the season is loaded
  again with `--backfill`.
- History starts with the first `dbt build`. If a game is loaded twice between builds,
  only the last version is seen.
- Like `snap_player_team`, the snapshot is lost if the warehouse is deleted.
- Goals and assists in the other tables always follow the latest credits.
