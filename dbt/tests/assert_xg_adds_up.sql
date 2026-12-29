-- A team's xG must equal the total of its players' own xG, and its opponent's xG against.
with team_games as (

    select * from {{ ref('fct_team_game') }}

),

player_games as (

    select * from {{ ref('fct_player_game') }}

),

player_totals as (

    select
        game_id,
        team_id,
        sum(xg) as xg
    from player_games
    group by 1, 2

)

select
    team_games.team_game_id,
    team_games.xg_for,
    player_totals.xg as players_xg,
    opponents.xg_against as opponent_xg_against
from team_games
left join player_totals
    on team_games.game_id = player_totals.game_id and team_games.team_id = player_totals.team_id
left join team_games as opponents
    on
        team_games.game_id = opponents.game_id
        and team_games.opponent_team_id = opponents.team_id
where
    abs(team_games.xg_for - coalesce(player_totals.xg, 0)) > 0.000001
    or abs(team_games.xg_for - opponents.xg_against) > 0.000001
