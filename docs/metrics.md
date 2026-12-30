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
- **xGF% is only as good as the xG model,** which is simple and rates shots right at the
  net too low ([ADR 0015](adr/0015-xg-model.md)).
- Shots blocked by a teammate count toward CF% ([ADR 0006](adr/0006-shot-attempts.md)).
  CF% has not been checked against the league's own totals.

## PDO

`pdo` and `team_pdo`: shooting % plus save %, usually read at 5v5. The parts are
`on_ice_shooting_pct` and `on_ice_save_pct`, or `team_shooting_pct` and `team_save_pct`.

- **Mostly luck.** It tends to drift back to 1.000, so a high PDO is a warning, not a
  skill. Over a full season here, teams run from 0.970 to 1.028 at 5v5.

## Points per 60

`points_per_60`: goals and assists per 60 minutes of ice time.

- **Noisy below about 200 minutes.** Set a minimum with `ice_time_minutes`.
- **All strengths only.** The warehouse has no 5v5 ice time yet, so asking for this at
  5v5 gives an error, not a wrong answer. Power-play regulars look better for it.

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
