{{ config(materialized='table') }}

with source as (

    select * from {{ source('nhl', 'boxscore') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by game_id order by _loaded_at desc) = 1

),

teams as (

    select
        game_id,
        cast(payload ->> '$.homeTeam.id' as integer) as team_id,
        true as is_home,
        payload -> '$.playerByGameStats.homeTeam' as team_players,
        _loaded_at
    from latest
    union all
    select
        game_id,
        cast(payload ->> '$.awayTeam.id' as integer) as team_id,
        false as is_home,
        payload -> '$.playerByGameStats.awayTeam' as team_players,
        _loaded_at
    from latest

),

players as (

    select
        game_id,
        team_id,
        is_home,
        -- Forwards, defense and goalies are separate lists.
        unnest(json_extract(team_players, '$.*[*]')) as player,
        _loaded_at
    from teams

),

renamed as (

    select
        game_id || '-' || (player ->> '$.playerId') as player_game_id,
        game_id,
        cast(player ->> '$.playerId' as integer) as player_id,
        team_id,
        is_home,
        player ->> '$.name.default' as player_name,
        player ->> '$.position' as position_code,
        cast(player ->> '$.sweaterNumber' as integer) as sweater_number,
        {{ clock_to_seconds("player ->> '$.toi'") }} as toi_seconds,
        -- Skaters only; null for goalies.
        cast(player ->> '$.shifts' as integer) as shifts,
        cast(player ->> '$.goals' as integer) as goals,
        cast(player ->> '$.assists' as integer) as assists,
        cast(player ->> '$.plusMinus' as integer) as plus_minus,
        cast(player ->> '$.sog' as integer) as shots_on_goal,
        cast(player ->> '$.hits' as integer) as hits,
        cast(player ->> '$.blockedShots' as integer) as blocked_shots,
        cast(player ->> '$.pim' as integer) as penalty_minutes,
        -- Goalies only; null for skaters.
        cast(player ->> '$.shotsAgainst' as integer) as shots_against,
        cast(player ->> '$.goalsAgainst' as integer) as goals_against,
        _loaded_at
    from players

)

select * from renamed
