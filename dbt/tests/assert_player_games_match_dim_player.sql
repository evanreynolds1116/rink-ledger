-- Each game a player dressed for must fall in exactly one dim_player row, with the
-- same team.
with player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

games as (

    select * from {{ ref('dim_game') }}

),

players as (

    select * from {{ ref('dim_player') }}

)

select
    player_games.player_game_id,
    count(players.player_key) as matching_rows
from player_games
inner join games on player_games.game_id = games.game_id
left join players
    on
        player_games.player_id = players.player_id
        and player_games.team_id = players.team_id
        and games.game_date >= players.valid_from
        and (games.game_date < players.valid_to or players.valid_to is null)
group by 1
having count(players.player_key) != 1
