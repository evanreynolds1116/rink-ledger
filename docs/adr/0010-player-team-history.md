# ADR 0010: Where a player's team history comes from

- **Date:** 2026-12-29
- **Status:** Accepted by the project owner on 2026-12-29. This changes the original
  plan, which built `dim_player` from `snap_player_team` only.

## Context

`dim_player` has one row per player per period with a team (SCD2), so that a traded
player's games attach to the right team on each date. The plan built it from daily
roster snapshots. Those start on the day of the first snapshot, and past rosters
cannot fill the gap, because they are not a history (ADR 0008).

Every boxscore lists who dressed for each team. In 41 games in December 2026, all 657
players who dressed and are also on a roster had the same team in both.

## Options

| Option | For | Against |
| --- | --- | --- |
| Roster snapshots only (the original plan) | One source; exact dates | No history before the first snapshot |
| Games only | Four full seasons | Misses players who have not dressed; a trade shows up only at the next game |
| **Both** | Full history, and exact dates from now on | Two sources to combine |

## Decision

- **Every game a player dresses for is a sighting** of their team on that date.
- **`snap_player_team` adds a sighting** when a player first appears on a roster or
  changes team. It is dated by when that roster was first loaded.
- `int_player_teams__observed` puts both together. If they disagree on a date, the
  game wins, because rosters are pulled in the morning and games are played later.
- `dim_player` starts a new row whenever the team changes from one sighting to the
  next. `valid_from` is included, `valid_to` is not, and is null for the current row.

## Consequences

- **For past trades, `valid_from` is the first game with the new team,** not the day of
  the trade. No game can attach to the wrong team, but days between games may.
- `valid_from_source` says whether a game or a roster started the row.
- A player who leaves every roster, for example when sent to the minors, keeps their
  last team here. The snapshot records when they left, in `dbt_valid_to`, and
  `roster_team_abbrev` is empty for them (ADR 0023).
- Name, position and size are the latest known on every row, not history.
- **A snapshot cannot be rebuilt.** If the warehouse is deleted, roster dates are lost
  and those moves fall back to the first game with the new team. The nightly run
  against MotherDuck keeps the lasting copy.
