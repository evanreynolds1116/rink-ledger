# ADR 0012: Shift reports fill gaps in the shift charts

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. Adds a source to ADR 0008.

## Context

The full load found 284 finished games in 2026-27 with no shift chart in the API. They
form three unbroken blocks: 2026020154-203, 299-358 and 385-558. Asking again returned
nothing. Without shifts, a game has no on-ice stats.

The league also publishes a shift report for each team in each game, as a web page. It
lists every shift with the player's sweater number and name, but no ids.

## Options

| Option | For | Against |
| --- | --- | --- |
| Leave the gaps | Nothing to build | No on-ice stats for almost half of this season so far |
| Use reports for every game | One source | Two pages per game; no ids; web pages change without notice |
| **Use reports only where the API has nothing** | Fills the gaps; the API stays the main source | Two sources to combine |

## Decision

- **After loading a set of games, the loader fetches both reports for each game that
  has no shift chart.** The API is still asked again on later runs, as in ADR 0008.
- **Raw data holds the shifts picked out of the page, as JSON,** in
  `raw.shift_reports`, one row per page. This is the one exception to storing responses
  exactly as received: a page is over 200 KB of mostly layout, and its shifts are
  about 60 KB.
- **Each page is checked before it is stored:** the game number must match, the game
  must be final, and periods must be a number or `OT`. A missing page (404) is logged as
  empty, not failed.
- **In `int_shifts__cleaned`, the API wins.** Reports are used only for games without a
  chart, and `shift_source` says which was used.
- **Players are matched by sweater number** within the game and team, from the boxscore.
- **Shifts get a new primary key,** `<game_id>-<player_id>-<shift_number>`, because
  reports have no shift ids.

## Result

| Check | Games | Result |
| --- | --- | --- |
| Reports against the API, where both exist | 4 | same shifts, except one that only the API has |
| Report ice time equals the boxscore | 7 from the gap | 280 of 280 player-games |
| Plus/minus from report shifts equals the league's | 7 from the gap | 252 of 252 skater-games |

## Consequences

- If the league fills a gap in the API later, its chart replaces the report on the next
  load and build.
- A test compares the two sources for one saved game. If the page layout changes, no
  shifts are found, and the game goes back to having no on-ice stats.
