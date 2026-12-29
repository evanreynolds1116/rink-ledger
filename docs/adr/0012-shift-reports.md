# ADR 0012: Shift reports replace missing and wrong shift charts

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. Adds a source to ADR 0008.
  Changed the same day, after checking four seasons: reports now also replace charts
  that disagree with the boxscore. At first they only filled gaps.

## Context

The full load found 284 finished games in 2026-27 with no shift chart in the API. They
form three unbroken blocks: 2026020154-203, 299-358 and 385-558. Asking again returned
nothing. Another 57 games in 2024-25 have the same gap. Without shifts, a game has no
on-ice stats.

Some charts that do exist are wrong. In 146 of 4,476, at least one player's ice time is
more than 5 seconds off the boxscore, or someone in the chart did not dress. The worst,
game 2025020565, also holds 667 shifts from game 2024020565.

The league also publishes a shift report for each team in each game, as a web page. It
lists every shift with the player's sweater number and name, but no ids.

## Options

| Option | For | Against |
| --- | --- | --- |
| Leave the gaps | Nothing to build | No on-ice stats for almost half of this season so far |
| Use reports for every game | One source | Two pages per game; no ids; web pages change without notice |
| Use reports only where the API has nothing | Fills the gaps | Keeps charts known to be wrong |
| **Use reports where the chart is missing or wrong** | Fixes both; the API stays the main source | Two sources to combine; every chart has to be checked |

## Decision

- **After loading a set of games, the loader fetches both reports for each game that
  has no shift chart, or whose chart disagrees with the boxscore.** A chart disagrees
  if anyone's ice time is more than 5 seconds off, or if it lists someone who did not
  dress. The API is still asked again for missing charts, as in ADR 0008.
- **Raw data holds the shifts picked out of the page, as JSON,** in
  `raw.shift_reports`, one row per page. This is the one exception to storing responses
  exactly as received: a page is over 200 KB of mostly layout, and its shifts are
  about 60 KB.
- **Each page is checked before it is stored:** the game number must match, the game
  must be final, and periods must be a number or `OT`. A missing page (404) is logged as
  empty, not failed.
- **In `int_shifts__cleaned`, reports win** where both teams' reports are loaded, since
  they are only loaded for games that need them. `shift_source` says which was used.
- **Shifts of players who did not dress are left out,** whichever source they are from.
- **Players are matched by sweater number** within the game and team, from the boxscore.
- **Shifts get a new primary key,** `<game_id>-<player_id>-<shift_number>`, because
  reports have no shift ids.

## Result

Before reports were used for every game that needed them:

| Check | Games | Result |
| --- | --- | --- |
| Reports against the API, where both exist | 4 | same shifts, except one that only the API has |
| Report ice time equals the boxscore | 7 from the gap | 280 of 280 player-games |
| Plus/minus from report shifts equals the league's | 7 from the gap | 252 of 252 skater-games |

Afterwards, on all four seasons, 487 games use reports: 341 with no chart and 146 with a
wrong one. Ice time equals the boxscore for all 19,476 of their player-games, and every
finished game has shifts.

## Consequences

- Once a game has both reports, it keeps using them, even if the league fixes its chart
  in the API later.
- A test compares the two sources for one saved game. If the page layout changes, no
  shifts are found, and the game goes back to having no on-ice stats.
