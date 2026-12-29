-- Ice time added up from shifts must agree with the boxscore. Charts have small
-- errors, so a game fails only if more than four players are off by over 30 seconds.
with player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

shift_time as (

    select
        game_id,
        player_id,
        sum(duration_seconds) as shift_seconds
    from shifts
    group by 1, 2

),

charted_games as (

    select distinct game_id from shifts

)

select
    player_games.game_id,
    count(*) as players_off
from player_games
inner join charted_games on player_games.game_id = charted_games.game_id
left join shift_time
    on
        player_games.game_id = shift_time.game_id
        and player_games.player_id = shift_time.player_id
where abs(player_games.toi_seconds - coalesce(shift_time.shift_seconds, 0)) > 30
group by 1
having count(*) > 4
