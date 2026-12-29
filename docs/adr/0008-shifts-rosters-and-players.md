# ADR 0008: Loading shifts, rosters, players and standings

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

Phase 2 adds four sources. ADR 0002's rules still apply: one row per key per
distinct version, every request logged. Checked against the live API on 2026-12-29:

- **Shifts:** 30 games from all four seasons. 28 were complete, and added up to the
  boxscore's ice time for nearly every player. **2 returned a valid but empty list**
  (2024021237 and 2026020478), though both games were played.
- **Rosters are not a history.** Mikko Rantanen played for Colorado, Carolina and
  Dallas in 2024-25, but is not on Colorado's or Carolina's roster for that season.
  Arizona's 2023-24 roster is empty.
- **Players:** the bio holds the current team and recent games, so it changes after
  almost every game.
- **Standings:** 32 teams on a date in season, an empty list out of season.

## Decisions

1. **Shifts load like play-by-play:** each finished game once, then again for 7 days.
2. **An empty shift list is not stored.** It is logged with the outcome `empty`,
   which is not a failure. The game stays unloaded, so the 7-day re-pull and any later
   `--season` run ask for it again.
3. **Rosters are pulled for the current season only,** for the teams in that day's
   standings, and only by `--date` runs within the last 7 days. An old date would
   store today's roster as if it were old news. The key is `<team>-<season>`, for
   example `DET-20262027`, because the response names neither.
4. **Players are pulled once,** when an id first appears in a boxscore or a roster.
   Pulling them daily would store a new version of nearly every player each night.
5. **Standings are pulled by the same `--date` runs** as rosters.

## Consequences

- Some games have no shift chart. ADR 0012 adds the league's shift reports for them. A
  game with neither has no shifts, so no ice time and no players on ice. Models must
  leave those games out of on-ice stats, not count them as zero.
- Team history before the first roster pull cannot come from rosters. Play-by-play
  lists who dressed for each team in every game (`rosterSpots`), and shows Rantanen
  with all three teams on the right dates. `dim_player` will need it for past seasons.
- A bio's current team, height and weight are as of the day it was loaded. Do not use
  its team for anything dated.
- Out of season there are no standings, so no rosters are pulled.
