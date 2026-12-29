# ADR 0005: Grain of the team dimension

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. This changes the original
  plan, which had one row per franchise.

## Context

Our data starts in 2023-24, and one team has moved and been renamed since then.
Checked against the league's schedule and stats APIs:

| Seasons | Team | `team_id` | `franchise_id` |
| --- | --- | --- | --- |
| 2023-24 | Arizona Coyotes | 53 | 28 |
| 2024-25 | Utah Hockey Club | 59 | 40 |
| 2025-26 on | Utah Mammoth | 68 | 40 |

The league treats Utah as a new franchise, not a continuation of Arizona. The other
31 teams kept one id throughout. Every event, game and boxscore carries `team_id`.

## Options

| Option | For | Against |
| --- | --- | --- |
| One row per franchise (the original plan) | Utah is one team across seasons | Every fact must first translate `team_id`; the 2024-25 name is lost |
| **One row per `team_id`, with its franchise** | Facts join directly; each season shows the name used then | A trend across seasons must group by franchise |

## Decision

One row per `team_id`. `franchise_id` and `franchise_name` are on every row, and
`franchise_name` is the franchise's current name.

Conference and division are the current ones, from a seed. No team changed
division in our seasons, so there is no history to keep yet.

## Consequences

- To follow a team across seasons, group by `franchise_name`. Grouping by
  `team_name` splits Utah in two.
- Arizona appears only in 2023-24 and is never combined with Utah.
- A new team id fails a relationships test until it is added to the seed.
- If the league realigns its divisions, this needs a row per team per season.
