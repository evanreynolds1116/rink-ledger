# ADR 0014: What the expected goals model sees

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29, after checking four seasons.
  The first version used common cut-offs: rebounds up to 3 seconds and rushes up to 4.

## Context

The plan calls for a simple, documented expected goals (xG) model: a logistic
regression on distance, angle, shot type, rebound and rush, trained once in Python and
applied in SQL. This record defines those inputs, and which shots the model covers.

The feed has no rebound or rush marker, so both come from the time since the event just
before. To choose cut-offs, 410,376 shots from four seasons were compared with other
shots of the same type from the same distance and angle:

| Shot | Shots | Scored | Same spot and type | Ratio |
| --- | --- | --- | --- | --- |
| 0-1 seconds after own attempt | 18,744 | 3.6% | 13.2% | 0.27 |
| **2-4 seconds after own attempt** | 29,862 | 15.0% | 9.5% | **1.58** |
| 0-3 seconds, the first rebound rule | 42,206 | 10.5% | 11.5% | 0.91 |
| 0-4 seconds after play outside the zone, the first rush rule | 7,787 | 3.5% | 5.4% | 0.65 |
| **5-10 seconds after play outside the zone** | 28,457 | 7.4% | 6.6% | **1.12** |

The first rebound rule mixed two opposite groups, so it told the model almost nothing.
The first rush rule pointed the wrong way.

## Decisions

1. **Unblocked attempts only.** A blocked shot's location is where it was blocked
   (ADR 0006).
2. **Some shots get no xG** (`is_xg_eligible` is false): shots at an empty net, penalty
   shots, and goals with no shot type, which are probably own goals (ADR 0006). They are
   different situations, and would distort a simple model. Shootouts are not in the
   table at all.
3. **Distance and angle** are measured to the center of the net, at x = 89, y = 0. The
   angle is 0 straight in front, 90 on the goal line and more behind the net. ADR 0022 adds
   how far the shot is inside the crease.
4. **Rebound:** the event just before is an attempt by the same team, 2 to 4 seconds
   earlier. Blocked attempts count.
5. **Quick follow-up:** the same, 0 or 1 second earlier. These rarely score, so they get
   their own flag. The feed does not say why.
6. **Rush:** the event just before is outside the shooting team's offensive zone, 5 to 10
   seconds earlier, and is not a faceoff. The zone comes from coordinates, because
   `zone_code` is unreliable for some events (ADR 0004).
7. **Shot types are grouped:** wrist, snap, slap, backhand, deflected (tip-ins too) and
   other. The rest are too rare to fit separately.

## Consequences

- xG totals leave out empty-net goals. Goals above expected must leave them out too, by
  using eligible shots only.
- The rush effect is small. Training keeps the flag only if it improves predictions on
  shots the model has not seen.
- Strength is not in the plan's inputs. Power-play shots score 1.18 times as often as
  others from the same spot, so training also tests adding it (ADR 0015 does).
- The cut-offs were chosen from the same seasons the model will be trained on. With this
  many shots, that should matter little.
- The feed has no passes or traffic in front of the net, so the model cannot see them.
