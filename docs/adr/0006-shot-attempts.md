# ADR 0006: What counts as a shot attempt

- **Date:** 2026-12-29
- **Status:** Accepted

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
official totals.**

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

## Consequences

- Fenwick, shots on goal and goals are not affected by the teammate rule.
- If official totals become available, compare them and revisit this.
- A blocked shot's coordinates are where it was blocked, not where it was taken, so
  blocked shots should not be used for shot distance.
