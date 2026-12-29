# ADR 0003: Strength state

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

Almost every hockey metric is split by strength (5v5, power play and so on). The
API gives a 4-digit `situationCode` on each event but does not document it.

**What the digits mean**, in order: away goalie, away skaters, home skaters, home
goalie. So `1551` is 5v5, and `1451` is an away team one player short. Evidence:

- Shift charts for game 2026020510: counting who was on the ice gave the same
  four digits on all 202 events that did not fall on a line change.
- 41 games from Dec 21-28, 2026: a shot lists a goalie exactly when the code says
  the defending net has one (all 3,404 goals, shots on goal and misses).

Two cases make a plain skater count misleading:

- A shorthanded team that pulls its goalie has five skaters (`1550`). That is not
  5v5 play, but the skater counts say 5 and 5.
- Penalty shots and shootout attempts have one skater and one goalie (`1010`,
  `0101`).

## Options

| Option | For | Against |
| --- | --- | --- |
| Skater counts only (`5v5`) | Simple | Mixes empty-net play into 5v5 |
| Categories only (power play, ...) | Easy to filter | Cannot tell 5v4 from 5v3 |
| **Both, with empty nets marked** | Precise and easy to filter | Two columns to explain |

## Decision

Both columns are from the point of view of **the team the event belongs to**, and
are null for events that belong to no team, such as stoppages.

- `strength_state`: own skaters, then opponent's, for example `5v4`. If either
  goalie is out, ` empty net` is added, for example `6v5 empty net`. Penalty shots
  and shootout attempts are `penalty shot`.
- `strength_category`, the first that applies:
  1. `shootout`: any event in the shootout
  2. `penalty_shot`: a single skater against a goalie
  3. `empty_net`: either goalie is out
  4. `even_strength`, `power_play` or `short_handed`: by skater count

## Consequences

- `strength_state = '5v5'` always means both goalies were in net.
- `empty_net` covers both the team that pulled its goalie and the team shooting at
  the empty net. `is_opponent_net_empty` tells them apart.
- A goalie pulled during a delayed penalty also counts as `empty_net`.
- Goals scored on a power play with an empty net are `empty_net` here, but the
  league counts them as power-play goals. Power-play totals will differ slightly
  from official ones.
