# Metrics

What each metric means, how it is worked out, and when not to trust it. The definitions
themselves are in [dbt/models/semantic/_metrics.yml](../dbt/models/semantic/_metrics.yml),
built from counts defined next to each table in `dbt/models/marts/`. The dashboard and
the AI demo use only these. [ADR 0017](adr/0017-semantic-layer.md) explains the design.

## Shares of play

Out of everything both teams did, how much was ours? 50% is even. Over a season, teams
at 5v5 run from about 40% to 60%.

| Metric | For a skater, while on the ice | For a team | Counts |
| --- | --- | --- | --- |
| Corsi For % (CF%) | `corsi_for_pct` | `team_corsi_for_pct` | All shot attempts, blocked and missed ones included |
| Fenwick For % (FF%) | `fenwick_for_pct` | `team_fenwick_for_pct` | Attempts that were not blocked |
| Expected goals % (xGF%) | `expected_goals_for_pct` | `team_expected_goals_for_pct` | Expected goals |

- **Score effects:** trailing teams shoot more. Of all 5v5 attempts here, 35% came from
  the trailing team and 29% from the leading one.
- **Skater numbers belong to everyone on the ice,** not to that skater alone.
- **xGF% is only as good as the xG model,** which is simple: it cannot see passes, screens or
  who is shooting, and rates sharp angles too high ([ADR 0015](adr/0015-xg-model.md),
  [ADR 0022](adr/0022-xg-inside-the-crease.md)).
- Shots blocked by a teammate count toward CF% ([ADR 0006](adr/0006-shot-attempts.md)).
  Attempts match MoneyPuck's to within 0.04% a season; the main difference is penalty shots,
  which are left out here ([ADR 0024](adr/0024-shot-attempt-check.md)).

## PDO

`pdo` and `team_pdo`: shooting % plus save %, usually read at 5v5. The parts are
`on_ice_shooting_pct` and `on_ice_save_pct`, or `team_shooting_pct` and `team_save_pct`.

- **Mostly luck.** It tends to drift back to 1.000, so a high PDO is a warning, not a
  skill. Over a full season here, teams run from 0.970 to 1.028 at 5v5.

## Rates per 60 minutes

What a skater does in 60 minutes of ice time, so players with different roles can be
compared.

| Metric | Per 60 minutes on the ice |
| --- | --- |
| `points_per_60` | The skater's own goals and assists |
| `expected_goals_for_per_60` | Expected goals by the skater's team |
| `expected_goals_against_per_60` | Expected goals by the opponent. Lower is better |

- **Compare players at 5v5.** At all strengths, power-play regulars look better, because
  scoring is easier there: 5v5 is 82% of skaters' ice time but 66% of their points.
- **Typical 5v5 points per 60 in 2025-26,** with 500 or more 5v5 minutes: 1.62 for forwards
  and 0.84 for defensemen. One in ten forwards passed 2.34.
- **Noisy below about 200 minutes.** Set a minimum with `skater_minutes`.
- **Two metrics for ice time:** `skater_minutes` can be filtered to 5v5. `ice_time_minutes` is
  the boxscore's total, goalies included, and cannot. The same goes for `skater_points` and
  `points`. [ADR 0021](adr/0021-ice-time-by-strength.md) explains how 5v5 is timed.

## Shot funnel

How far attempts get, and the share that survives each step. All four seasons:

| Step | Metric | Rate |
| --- | --- | --- |
| Attempts that were not blocked | `unblocked_rate` | 72.4% |
| Unblocked attempts on goal | `on_goal_rate` | 66.5% |
| Shots on goal that scored | `shooting_pct` | 10.7% |

The counts are `shot_attempts`, `unblocked_attempts`, `shots_on_goal` and `goals`.
`goal_rate` skips a step: goals per unblocked attempt, misses included. The shot map uses
it, because blocked shots are recorded where they were blocked, not where they were taken.

- **Blocks and misses are recorded by each arena's scorers.** The share of attempts
  recorded as blocked runs from 26% to 30% by arena, so compare teams with care.
- Penalty shots are left out of attempts, but their goals and shots on goal count, as in
  the boxscore ([ADR 0011](adr/0011-player-and-team-game-facts.md)).

## Goals above expected

`goals_above_expected`: goals minus `expected_goals`, for shooters or teams. Above zero
means more goals than the shots were worth.

- **Small samples swing widely.**
- **Only shots with an xG count,** so empty-net goals and penalty shots are left out on
  both sides (`goals_with_xg`).

## Asking for a metric

```sh
uv run mf query --metrics team_expected_goals_for_pct,team_pdo \
  --group-by team__team_name \
  --where "{{ Dimension('team_game_strength__is_5v5') }} and {{ Dimension('game__season_id') }} = 20262027"
```

- **5v5 is a filter:** `player_game_strength__is_5v5`, `team_game_strength__is_5v5` or
  `shot__is_5v5`.
- **Shootouts are always left out. Playoffs are not:** filter on `game__game_type`.
- **Group skaters by `player` as well as `player__player_name`.** The league has had two
  players each named Sebastian Aho, Elias Pettersson and Matt Murray.
- **Group teams by `team__franchise_name`** to keep Utah together across its rename.
- **For a minimum, use `player_season`:** a metric filter ignores the query's other
  filters, so grouping it by `player` would count every season.

```sh
# Best 5v5 xGF% among defensemen with 500+ minutes this season
uv run mf query --metrics expected_goals_for_pct \
  --group-by player,player__player_name \
  --where "{{ Dimension('player_game_strength__is_5v5') }} and {{ Dimension('game__season_id') }} = 20262027 and {{ Dimension('game__game_type') }} = 'regular_season' and {{ Dimension('player_game__position_code') }} = 'D' and {{ Metric('ice_time_minutes', ['player_season']) }} >= 500" \
  --order=-expected_goals_for_pct --limit 10
```
