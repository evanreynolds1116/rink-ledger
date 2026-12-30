# ADR 0011: What the player and team game facts count

- **Date:** 2026-12-29
- **Status:** Accepted

## Context

`fct_player_game` and `fct_team_game` combine boxscores, play-by-play and shift
charts. The sources overlap, and each leaves something out:

- The boxscore has no assists for goalies. Three goalies had one in 41 games.
- Some games have no shift chart, so nobody's on-ice counts are known (ADR 0008).
- During a penalty shot, the charts still list everyone (ADR 0009).
- A final score includes one extra goal for winning a shootout.

## Decisions

1. **`fct_player_game` has a row for everyone who dressed,** including a backup goalie
   who never played. `toi_seconds` is 0 for them.
2. **Goals, assists and points are counted from goal events,** not the boxscore, so
   goalies get their assists. Ice time, hits, blocks, penalty minutes, plus/minus and
   goalie numbers are the boxscore's.
3. **Shot attempts leave out shootouts and penalty shots,** for players and teams.
   Goals and official shots on goal leave out shootouts only, as the boxscore does.
4. **On-ice counts are null, not zero, when they are unknown:** for goalies, and in
   games without a shift chart. `has_shift_data` marks those games.
5. **On-ice counts come twice: in all situations, and at 5v5.** The grain is one row
   per game, so strength has to be a column here. Other strengths can be counted from
   `fct_shot_attempts` and `int_events__players_on_ice`.
6. **`fct_team_game` has both `goals_for` and `final_score_for`.** Only the second
   includes the extra shootout goal.
7. **`fct_player_game` carries `player_key`,** the `dim_player` row for that date.
   `fct_shifts` does not: it loads incrementally, and loading an older game can change
   a player's keys (ADR 0010).
8. **`fct_team_game` leaves a finished game out until its events are loaded.** Added on
   2026-12-30. The first nightly run came after an afternoon game: the schedule had its
   result, but its events were not due until the next night. Both teams got a row with
   a result and no shots.

## Consequences

- Averages of on-ice columns skip unknown games on their own. Rates must also leave
  those games' ice time out.
- 5v5 ice time is not here yet, so 5v5 counts can give percentages but not per-60
  rates.
- Expected goals come from `int_shots__xg` (ADR 0015).
