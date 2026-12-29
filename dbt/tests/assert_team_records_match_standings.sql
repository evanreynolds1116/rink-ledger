-- Wins, losses and points added up from fct_team_game must equal the league standings
-- on the same date. A team is compared only when we have all of its games, so a small
-- sample of games does not fail.
with team_games as (

    select * from {{ ref('fct_team_game') }}

),

standings as (

    select * from {{ ref('stg_nhl__standings') }}

),

teams as (

    select * from {{ ref('dim_team') }}

),

games as (

    select * from {{ ref('dim_game') }}

),

records as (

    select
        standings.standings_team_id,
        standings.games_played as league_games_played,
        standings.wins as league_wins,
        standings.overtime_losses as league_overtime_losses,
        standings.points as league_points,
        count(*) as games_played,
        count(*) filter (where team_games.result = 'win') as wins,
        count(*) filter (where team_games.result = 'overtime_loss') as overtime_losses,
        sum(team_games.standings_points) as points
    from standings
    inner join teams on standings.team_abbrev = teams.team_abbrev
    inner join team_games
        on
            teams.team_id = team_games.team_id
            and standings.season_id = team_games.season_id
            and standings.standings_date >= team_games.game_date
    inner join games on team_games.game_id = games.game_id
    where games.game_type = 'regular_season'
    group by 1, 2, 3, 4, 5

)

select *
from records
where
    games_played = league_games_played
    and (
        wins != league_wins
        or overtime_losses != league_overtime_losses
        or points != league_points
    )
