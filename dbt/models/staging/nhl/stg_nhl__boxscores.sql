with source as (

    select * from {{ source('nhl', 'boxscore') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by game_id order by _loaded_at desc) = 1

),

renamed as (

    select
        game_id,
        cast(payload ->> '$.season' as integer) as season_id,
        cast(payload ->> '$.gameType' as integer) as game_type_id,
        cast(payload ->> '$.gameDate' as date) as game_date,
        payload ->> '$.gameState' as game_state,
        payload ->> '$.gameOutcome.lastPeriodType' as last_period_type,
        cast(payload ->> '$.homeTeam.id' as integer) as home_team_id,
        cast(payload ->> '$.homeTeam.score' as integer) as home_score,
        cast(payload ->> '$.homeTeam.sog' as integer) as home_shots_on_goal,
        cast(payload ->> '$.awayTeam.id' as integer) as away_team_id,
        cast(payload ->> '$.awayTeam.score' as integer) as away_score,
        cast(payload ->> '$.awayTeam.sog' as integer) as away_shots_on_goal,
        _loaded_at
    from latest

)

select * from renamed
