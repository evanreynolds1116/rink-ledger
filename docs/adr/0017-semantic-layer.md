# ADR 0017: The semantic layer

- **Date:** 2026-12-30
- **Status:** Accepted by the project owner on 2026-12-30. Adds two tables that were not in
  the plan.

## Context

The plan defines each metric once in MetricFlow, for the dashboard and the AI demo to
share, with 5v5 as a filter and not a separate metric. Three things get in the way:

- `fct_player_game` and `fct_team_game` hold 5v5 as a second set of columns (ADR 0011).
  A filter picks rows, so it cannot choose between columns.
- A share such as CF% means one thing for a team and another for a skater, who only gets
  what happened while they were on the ice. Adding up skaters counts each shot about
  five times.
- Players change teams, and `dim_player` has a row for each spell (ADR 0010).

## Options for 5v5

| Option | For | Against |
| --- | --- | --- |
| A second metric for each 5v5 column | No new tables | Every metric defined twice |
| **Tables with 5v5 as a row** | One definition, 5v5 is a filter | Two more tables |
| Metrics straight from on-ice events | Any strength, not only 5v5 | About ten rows per shot, and slow |

## Decisions

1. **`fct_player_game_strength` and `fct_team_game_strength`** split each row in two, 5v5
   and everything else. The two rows add up to the original.
2. **Skaters and teams get separate metrics,** such as `corsi_for_pct` and
   `team_corsi_for_pct`, because they count different things.
3. **Players are joined by date.** `dim_player` has validity dates, so MetricFlow picks
   the row for the day of the game.
4. **Counts are defined next to their table, and headline metrics in
   `models/semantic/`.** This is dbt's current YAML format, new in dbt 1.12. The older one
   keeps everything in one place, but dbt now calls it legacy.
5. **Shootouts are filtered out inside the metrics.** Penalty shots are left out of
   attempts but not of goals, as in ADR 0011. Playoffs are included unless filtered out.
6. **`player_season` is a key for minimums,** such as 500 minutes this season. A metric
   filter in MetricFlow ignores the query's other filters and takes one grouping, so by
   `player` it would add up every season. It keeps the playoffs separate.

## Consequences

- Every headline metric was compared with the same number in plain SQL on four seasons:
  10,524 rows over five groupings, with no differences.
- Other strengths, such as the power play, are together in one row for skaters and
  teams. Shot metrics can use every strength.
- Points per 60 could not be filtered to 5v5 until there was 5v5 ice time (ADR 0021).
- `per_60` was planned as a macro. The rate is now a metric, so the macro is not needed.
