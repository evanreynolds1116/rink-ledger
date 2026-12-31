# ADR 0006: What counts as a shot attempt

- **Date:** 2026-12-29
- **Status:** Accepted. Updated the same day after checking all four seasons.

## Context

Corsi and Fenwick are both built on shot attempts, so their definition affects most
metrics. Goals, shots on goal, misses and shots blocked by an opponent are standard.
Two kinds of event are less clear:

- **Shots blocked by a teammate** (`blocked-shot` with reason `teammate-blocked`):
  107 of 4,608 attempts in 41 games, or 2.3%. The feed credits them to the shooter's
  team, like any other blocked shot.
- **`failed-shot-attempt`** (type 537): seen once, in a shootout, with no shot type.

The league publishes shot-attempt totals, but its stats API refused the queries
needed to compare them with ours. **This definition has not been checked against
official totals.** It has since been checked against MoneyPuck's: see
[ADR 0024](0024-shot-attempt-check.md).

## Options for shots blocked by a teammate

| Option | For | Against |
| --- | --- | --- |
| Leave them out | They never got past the shooter's own team | Drops attempts that the feed records as shots |
| **Count them, with a flag** | Follows the feed; Corsi measures attempts, whoever stops them | May differ slightly from sources that leave them out |

## Decision

- An attempt is a goal, shot on goal, missed shot or blocked shot. Shots blocked by
  a teammate count, and `is_blocked_by_teammate` marks them.
- `failed-shot-attempt` does not count.
- `funnel_stage` is the furthest point an attempt reached: `blocked`, `missed`,
  `saved` or `goal`.
- Shootout attempts are in `fct_shot_attempts` with `strength_category = 'shootout'`.
  Metrics must leave them out, as the plan's default filters do.

- `is_official_shot_on_goal` marks the shots the boxscore counts (see below).

## Update: goals that are not shots on goal

In four seasons, 86 goals have no shot type. The boxscore counts each as a goal but
not as a shot on goal: those 86 team-games were each one shot too high, and every
other team-game matched. They are probably own goals, but the feed does not say.

They stay `is_on_goal`, so each funnel stage still contains the next. The separate
`is_official_shot_on_goal` leaves them out, along with shootout attempts, and equals
the boxscore for every team in every game.

## Consequences

- For shot totals and shooting percentage, use `is_official_shot_on_goal`.
- Fenwick, shots on goal and goals are not affected by the teammate rule.
- If official totals become available, compare them and revisit this.
- A blocked shot's coordinates are where it was blocked, not where it was taken, so
  blocked shots should not be used for shot distance.
