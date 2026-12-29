# ADR 0014: What the expected goals model sees

- **Date:** 2026-12-29
- **Status:** Proposed. The rebound and rush cut-offs come from common practice and a
  48-game trial. They will be confirmed or changed on all four seasons before the model
  is trained.

## Context

The plan calls for a simple, documented expected goals (xG) model: a logistic
regression on distance, angle, shot type, rebound and rush, trained once in Python and
applied in SQL. This record defines those inputs, and which shots the model covers.

In 48 games, goal rates by distance and by time since the team's own last attempt were:

| Distance | Goals | | After own shot or miss | Goals |
| --- | --- | --- | --- | --- |
| under 10 ft | 13.6% | | 0-1 seconds | 5.0% |
| 10-20 ft | 10.2% | | 2 seconds | 18.4% |
| 20-30 ft | 8.8% | | 3 seconds | 21.2% |
| 30-40 ft | 5.3% | | 4 seconds | 22.0% |
| 40-60 ft | 2.7% | | 5 seconds or more | 6.3% |

## Decisions

1. **Unblocked attempts only.** A blocked shot's location is where it was blocked
   (ADR 0006).
2. **Some shots get no xG** (`is_xg_eligible` is false): shots at an empty net, penalty
   shots, and goals with no shot type, which are probably own goals (ADR 0006). They are
   different situations, and would distort a simple model. Shootouts are not in the
   table at all.
3. **Distance and angle** are measured to the center of the net, at x = 89, y = 0. The
   angle is 0 straight in front, 90 on the goal line and more behind the net.
4. **Rebound:** the event just before is an attempt by the same team, at most 3 seconds
   earlier. Blocked attempts count.
5. **Rush:** the event just before is outside the shooting team's offensive zone, at most
   4 seconds earlier, and is not a faceoff. The zone comes from coordinates, because
   `zone_code` is unreliable for some events (ADR 0004).
6. **Shot types are grouped:** wrist, snap, slap, backhand, deflected (tip-ins too) and
   other. The rest are too rare to fit separately.

## Consequences

- xG totals leave out empty-net goals. Goals above expected must leave them out too, by
  using eligible shots only.
- Strength is not an input, as planned. Power-play shots scored more often in the trial
  (10.7% against 6.3%), so `strength_category` is kept in the table, and training should
  check whether it earns a place.
- The feed has no passes or traffic in front of the net, so the model cannot see them.
