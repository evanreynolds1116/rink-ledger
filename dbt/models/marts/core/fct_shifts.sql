{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='game_id',
        on_schema_change='fail'
    )
}}

with
-- Changed games are replaced whole, as in fct_events (ADR 0007).
{% if is_incremental() %}
    watermark as (

        select coalesce(max(_loaded_at), timestamp '1900-01-01') as loaded_through
        from {{ this }}

    ),
{% endif %}

shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

games as (

    select * from {{ ref('dim_game') }}

)

select
    -- keys
    shifts.shift_id,
    shifts.game_id,
    games.game_date,
    games.season_id,
    games.game_type_id,
    shifts.player_id,
    shifts.team_id,
    case
        when shifts.team_id = games.home_team_id then games.away_team_id
        else games.home_team_id
    end as opponent_team_id,
    shifts.team_id = games.home_team_id as is_home,
    shifts.is_goalie,

    -- when
    shifts.shift_number,
    shifts.period_number,
    shifts.start_seconds,
    shifts.end_seconds,
    (shifts.period_number - 1) * 1200 + shifts.start_seconds as game_start_seconds,
    shifts.duration_seconds,

    shifts.shift_source,

    shifts._loaded_at
from shifts
inner join games on shifts.game_id = games.game_id
{% if is_incremental() %}
    inner join watermark on shifts._loaded_at > watermark.loaded_through
{% endif %}
