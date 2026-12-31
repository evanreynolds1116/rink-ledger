{{ config(materialized='table') }}

with stretches as (

    select * from {{ ref('int_strength__timed') }}

),

shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

games as (

    select * from {{ ref('stg_nhl__games') }}

),

-- Shifts start and end on a change, so each stretch is inside a shift or outside it.
player_stretches as (

    select
        shifts.game_id,
        shifts.player_id,
        shifts.team_id,
        shifts.is_goalie,
        stretches.duration_seconds,
        case
            when shifts.team_id = games.home_team_id
                then {{ strength_state(
                    'stretches.home_skaters',
                    'stretches.away_skaters',
                    'stretches.home_goalies',
                    'stretches.away_goalies'
                ) }}
            else {{ strength_state(
                'stretches.away_skaters',
                'stretches.home_skaters',
                'stretches.away_goalies',
                'stretches.home_goalies'
            ) }}
        end as strength_state
    from shifts
    inner join games on shifts.game_id = games.game_id
    inner join stretches
        on
            shifts.game_id = stretches.game_id
            and shifts.period_number = stretches.period_number
            and shifts.start_seconds <= stretches.start_seconds
            and shifts.end_seconds > stretches.start_seconds

)

select
    game_id || '-' || player_id || '-' || strength_state as ice_time_id,
    game_id,
    player_id,
    team_id,
    is_goalie,
    strength_state,
    cast(sum(duration_seconds) as integer) as toi_seconds
from player_stretches
group by 1, 2, 3, 4, 5, 6
