# ADR 0009: Shift boundaries and who is on the ice

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

On-ice stats need to know who was on the ice for each event. Shifts and events are
both timed to the second, so many events fall on the exact second where one player's
shift ends and another's starts. Shift charts also contain repeated and overlapping
shifts.

`situationCode` gives the number of skaters independently (ADR 0003), so each rule
can be scored. These are the shares of events, in 41 games, where both teams' skater
counts matched it:

| Who counts at the exact second | Faceoffs | Goals | Penalties | Shots on goal |
| --- | --- | --- | --- | --- |
| Players going off (`start < t <= end`) | 84.7% | **99.6%** | **99.4%** | **99.3%** |
| Players coming on (`start <= t < end`) | **99.3%** | 70.8% | 10.4% | **99.3%** |
| Both | 19.1% | 3.2% | 4.5% | 95.5% |

This fits the game. A goal or penalty stops play, and the change happens after it. A
faceoff starts play, with the new players already out.

## Decisions

1. **A faceoff counts players coming on; every other event counts players going
   off.** The `is_on_ice` macro holds the rule.
2. **Overlapping shifts are merged.** If a player's shift starts before their last one
   ended, it is the same time on ice, charted twice. Shifts that only touch stay
   separate. Rows with no length are dropped. This raises the player-games whose ice
   time equals the boxscore from 1,593 to 1,627 of 1,640.
3. **`int_events__players_on_ice` holds skaters only,** for events that belong to a
   team, outside the shootout. The goalie in net is already on the event.
4. **Goalies are identified by their position in that game's boxscore.** Anyone not in
   it did not dress, and their shifts are left out.

## Result

With these rules, skater counts match on 99.82% of 10,453 events, and never exceed 6.

Plus/minus worked out from the players on ice for each goal equals the league's own
figure for all 1,476 skater-games.

On all four seasons (4,817 games), once wrong charts are replaced (ADR 0012):

| Check | Result |
| --- | --- |
| Ice time equals the boxscore | 192,450 of 192,659 player-games; the rest are at most 5 seconds off |
| Plus/minus equals the league's | 173,287 of 173,393 skater-games |
| More than six skaters on the ice | 15 events, in 14 games |

The errors that remain are around line changes, where the time of the event or of the
change is slightly off.

## Consequences

- Games with neither a shift chart nor shift reports have no rows in either model
  (ADR 0012).
- About 0.2% of events have one skater too many or too few, from errors in the charts.
  They are kept as charted. A test fails any game where more than 10% are wrong.
- Two more tests allow for those errors. A game fails if more than two events have over
  six skaters, or if plus/minus is off for more than 12 skaters, the most seen in one
  game. With the rule in decision 1 reversed, 4,711 of 4,817 games fail the second test.
- During a penalty shot the charts still list everyone, so the count does not match.
  On-ice metrics must leave penalty shots out, as the default filters do.
