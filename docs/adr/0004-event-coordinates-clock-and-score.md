# ADR 0004: Event coordinates, game clock and score state

- **Date:** 2026-12-29
- **Status:** Accepted. Updated the same day after checking all four seasons.

## Context

Raw coordinates are fixed to the rink, so a team's shots switch ends each period.
Shot maps and xG need every team attacking the same way. Two fields could tell us
the direction: `homeTeamDefendingSide`, or `zoneCode`.

In 41 games, the two agreed on all 7,824 events outside the neutral zone, except
blocked shots. There, `zoneCode` is from the **blocking** team's side, while the
event belongs to the **shooting** team.

## Decisions

1. **Direction comes from `homeTeamDefendingSide`,** not `zoneCode`.
   `x_coord_attacking` and `y_coord_attacking` turn the rink so the event's team
   always attacks toward positive x. The net it shoots at is at x = 89. Both axes
   flip together (a half turn), so left and right stay correct.
2. **`game_seconds_elapsed`** counts from the opening faceoff, with 1,200 seconds
   per period. Overtime starts at 3,600. The shootout has no clock, so its events
   get 3,900, the end of a 5-minute overtime.
3. **Score state is the score before the event,** from the event team's side. A
   goal that breaks a tie happened while `tied`. The score is counted from earlier
   goal events, because the API only gives it on goals. Shootout goals do not
   change it.

## Consequences

- Do not use `zone_code` on blocked shots without allowing for whose side it is.
- A singular test compares the turned coordinates with `zone_code`, so a wrong rink
  side in the source shows up.

## Update: all four seasons

In 4,817 games the rink side is never wrong for a whole period, so decision 1 stands.
`zoneCode` is less reliable than the first 41 games suggested:

- **Giveaways and takeaways in 2024-25:** 2,564 have a zone at the opposite end from
  their coordinates, about 5% of that season's. Other seasons have 8.
- **Shots:** 23 are mislabelled, never more than 3% of a period.

We trust the coordinates. The test leaves out giveaways and takeaways, and fails a
period only if at least two events and more than 10% disagree. Do not use `zone_code`
for 2024-25 giveaways and takeaways.
