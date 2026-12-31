{{ config(materialized='table') }}

with shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

games as (

    select * from {{ ref('stg_nhl__games') }}

),

-- Every second at which somebody came on or went off.
changes as (

    select
        game_id,
        period_number,
        start_seconds as change_seconds
    from shifts
    union
    select
        game_id,
        period_number,
        end_seconds as change_seconds
    from shifts

),

-- From one change to the next, the same players are on the ice.
stretches as (

    select
        game_id,
        period_number,
        change_seconds as start_seconds,
        lead(change_seconds) over (
            partition by game_id, period_number
            order by change_seconds
        ) as end_seconds
    from changes

),

counted as (

    select
        stretches.game_id,
        stretches.period_number,
        stretches.start_seconds,
        stretches.end_seconds,
        count(*) filter (where shifts.team_id = games.home_team_id and not shifts.is_goalie)
            as home_skaters,
        count(*) filter (where shifts.team_id = games.away_team_id and not shifts.is_goalie)
            as away_skaters,
        count(*) filter (where shifts.team_id = games.home_team_id and shifts.is_goalie)
            as home_goalies,
        count(*) filter (where shifts.team_id = games.away_team_id and shifts.is_goalie)
            as away_goalies
    from stretches
    inner join games on stretches.game_id = games.game_id
    inner join shifts
        on
            stretches.game_id = shifts.game_id
            and stretches.period_number = shifts.period_number
            and stretches.start_seconds >= shifts.start_seconds
            and stretches.start_seconds < shifts.end_seconds
    -- The last change of a period starts nothing.
    where stretches.end_seconds is not null
    group by 1, 2, 3, 4

)

select
    game_id || '-' || period_number || '-' || start_seconds as stretch_id,
    game_id,
    period_number,
    start_seconds,
    end_seconds,
    end_seconds - start_seconds as duration_seconds,
    home_skaters,
    away_skaters,
    home_goalies,
    away_goalies,
    home_skaters = 5 and away_skaters = 5 and home_goalies = 1 and away_goalies = 1 as is_5v5
from counted
