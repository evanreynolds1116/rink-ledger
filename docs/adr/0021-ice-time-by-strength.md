# ADR 0021: Ice time by strength

- **Date:** 2026-12-30
- **Status:** Accepted by the project owner on 2026-12-30.

## Context

Points per 60 mixed power-play time with even-strength time, because the boxscore only has
total ice time. No API field gives 5v5 time, so it has to be worked out.

## Options for timing 5v5

| Option | For | Against |
| --- | --- | --- |
| Carry each event's situation code forward to the next event | No shifts needed | Nothing is logged when a penalty ends, so changes are noticed late: a typical game is 37 seconds off, the worst 228 |
| **Count who is on the ice between line changes** | Exact to the second, and gives every strength | A join of 1.9 million stretches to 3.6 million shifts, about 3 seconds |

## Options for the metrics

| Option | For | Against |
| --- | --- | --- |
| Replace `ice_time_minutes` and `points` with versions that split | One of each | Totals would lose goalies, and any game still waiting for its shifts |
| **Add `skater_minutes` and `skater_points`** | Totals stay complete | Two metrics for ice time, told apart by their descriptions |

## Decisions

1. **`int_strength__timed` cuts each game at every line change** and counts the skaters and
   goalies on each side in between. 5v5 is five skaters and a goalie each, as in ADR 0003.
2. **`int_ice_time__split` adds that up** per player, game and strength.
3. **A shift covers its first second and not its last,** so no second counts twice. The
   tie-break in ADR 0009 is for placing events, and is not needed here.
4. **`fct_player_game` gets `toi_seconds_5v5` and `points_5v5`.** A point is 5v5 if the goal
   was. Total ice time is still the boxscore's. 5v5 time is capped at it, which changed 2
   player-games by at most 5 seconds.
5. **`points_per_60` now uses the split,** so 5v5 is a filter like everywhere else
   (ADR 0017). `expected_goals_for_per_60` and `expected_goals_against_per_60` are new.

## Result

| Check | Result |
| --- | --- |
| Power-play, shorthanded and even-strength time against the league's shift reports | Equal to the second for all 288 skaters in 8 games |
| 5v5 against the situation code, for events between line changes | Agrees on 99.99% of 969,636 events |
| The three rates and two counts against plain SQL | No differences in 4,639 player seasons, at 5v5 and at all strengths |

5v5 is 82% of skaters' ice time and 66% of their points.

## Consequences

- Points per 60 at all strengths did not change for skaters. Goalies no longer have one.
- A test fails any game where more than 5% of events disagree with the timing. The worst so
  far has 2.3%.
- Five of the 8 report games also got their shifts from those reports, so for them the
  check covers the counting and not the shifts.
- Teams have no 5v5 ice time metric yet. `int_strength__timed` has what it needs.
- A chart error can leave one skater on the ice for a moment, which is labelled
  `penalty shot`. It comes to one second in four seasons.
