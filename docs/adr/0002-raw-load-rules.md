# ADR 0002: How raw data is loaded and versioned

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

`rink load` copies NHL API responses into `raw.*`. The league corrects scoring
credit after games, so a finished game has to be pulled again for a while, and
dbt must be able to see what changed. A full backfill is also long (about 1,400
games a season, two calls each, one request per second), so it has to survive
being interrupted.

Checked against the live API on 2026-12-29:

- Any in-season `schedule/{date}` response carries that season's
  `regularSeasonStartDate` and `playoffEndDate`.
- `gameType` values in the schedule: 1 (preseason), 2 (regular season),
  3 (playoffs), and 4 and 12 around the February 2024 All-Star break.
- Canceled games stay in the schedule with `gameState = FUT`.

## Options for the raw grain

| Option | For | Against |
| --- | --- | --- |
| One row per game, overwritten | Small and simple | Loses the history that `fct_scoring_changes` needs |
| One row per pull | Complete record | Eight or more copies of nearly every game, almost all identical |
| **One row per distinct version** | Keeps every change, no duplicates | "When did we last check?" needs a separate log |

## Decisions

1. **Grain: one row per key per distinct version.** A pull is inserted only if
   its SHA-256 differs from the latest stored version of the same key. If a
   payload changes and later changes back, that is a third version. The key is
   `game_id`, or `schedule_start_date` for `raw.schedule`.
2. **`raw._load_log` has one row per request made,** including unchanged and
   failed ones. It answers when a game was last checked.
3. **Payloads are stored as received.** Python checks only that the body is for
   the right game, that the game is finished, and that the main section exists,
   so a partial response is never recorded as a loaded game.
4. **Only regular season and playoff games** (`gameType` 2 and 3) are loaded.
   Preseason and All-Star games would distort every rate stat.
5. **What gets pulled.** A finished game (`FINAL` or `OFF`, ADR 0001) is pulled
   if it was never loaded or was played in the last 7 days. Each endpoint is
   checked separately, so a failed boxscore does not cause play-by-play to be
   pulled again.
   - `--season` walks the season's schedule week by week. Running it again
     after an interruption continues where it stopped.
   - `--date D` covers `D` and the 7 days before it. This is the nightly job.
   - `--backfill` pulls games again even if they are already loaded.
6. **Failures are logged and skipped,** and the command exits with code 1. After
   5 failures in a row it stops, since the API is probably down or blocking us.

## Consequences

- Staging must pick the latest `_loaded_at` per key. For schedules it must
  dedupe on game id, because the weeks fetched can overlap.
- A payload can change for reasons that are not corrections, such as an added
  video link. `snap_goal_credits` therefore compares scorer and assists, not
  the payload hash.
- Credit changes made more than 7 days after a game are missed unless
  `--backfill` is run.
- DuckDB allows one writing process at a time, so dbt cannot build into the
  same file while a load is running.
