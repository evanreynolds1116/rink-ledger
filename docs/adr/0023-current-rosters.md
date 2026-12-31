# ADR 0023: Where the dashboard's rosters come from

- **Date:** 2026-12-30
- **Status:** Accepted by the project owner on 2026-12-30.

## Context

The dashboard needs a page with each team's current roster. The league's roster for every team
is already loaded each night (ADR 0008), but only `snap_player_team` used it.

`dim_player` is not a roster. A player who is sent to the minors keeps their last team there
(ADR 0010). Of 1,431 players with a current row, 623 are on no roster.

The dashboard also reads only what MetricFlow returns (ADR 0018), and a roster is not a metric.

## Options

| Option | For | Against |
| --- | --- | --- |
| Read `stg_nhl__rosters` in the export | No model changes | The dashboard would skip the marts |
| A new roster table, one row per player per team | A clear grain | Repeats the name and bio, for two new columns |
| **Two columns on `dim_player`** | One place for what we know about a player | The same value repeats on each of a player's rows |

## Decisions

1. **`dim_player` gets `roster_team_abbrev` and `roster_sweater_number`,** empty for players on
   no current roster. Like name and size, they are the latest known on every row, not history.
2. **If two rosters list a player, the one that changed last wins,** as in `snap_player_team`.
3. **The export asks MetricFlow for player details without a metric.** The bio columns became
   dimensions for this, so metrics can be split by them too.
4. **Season numbers are for the whole season,** with every team the player was on. They are the
   same metrics as on the player cards. Goalies only get games played, because no goalie
   metric is defined yet.

## Consequences

- To find a player's team in a past game, use `team_id`. Filtering old games by
  `roster_team_abbrev` gives the games of today's roster, wherever they were played.
- A roster is as fresh as the last nightly run, so a trade shows up the next morning.
- Age is worked out on the page, as of the last game in the data.
