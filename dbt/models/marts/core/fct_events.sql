{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='game_id',
        on_schema_change='fail'
    )
}}

with
-- Changed games are replaced whole, so events a correction removed go too (ADR 0007).
{% if is_incremental() %}
    watermark as (

        select coalesce(max(_loaded_at), timestamp '1900-01-01') as loaded_through
        from {{ this }}

    ),
{% endif %}

events as (

    select * from {{ ref('int_events__enriched') }}

)

select
    -- keys
    events.event_id,
    events.game_id,
    events.game_date,
    events.season_id,
    events.game_type_id,
    events.event_type_id,
    events.event_owner_team_id as team_id,
    events.opponent_team_id,
    events.is_home_event,

    -- when
    events.sort_order,
    events.period_number,
    events.period_type,
    events.period_seconds_elapsed,
    events.game_seconds_elapsed,

    -- situation
    events.home_skaters,
    events.away_skaters,
    events.is_home_goalie_in_net,
    events.is_away_goalie_in_net,
    events.strength_state,
    events.strength_category,
    events.is_opponent_net_empty,
    events.home_score_before,
    events.away_score_before,
    events.score_differential,
    events.score_state,

    -- where
    events.zone_code,
    events.x_coord,
    events.y_coord,
    events.x_coord_attacking,
    events.y_coord_attacking,

    -- shots and goals
    events.shot_type,
    events.shooting_player_id,
    events.scoring_player_id,
    events.assist1_player_id,
    events.assist2_player_id,
    events.goalie_in_net_id,
    events.blocking_player_id,

    -- other events
    events.faceoff_winning_player_id,
    events.faceoff_losing_player_id,
    events.hitting_player_id,
    events.hittee_player_id,
    events.puck_player_id,
    events.penalty_player_id,
    events.penalty_drawn_by_player_id,
    events.penalty_served_by_player_id,
    events.penalty_type_code,
    events.penalty_description,
    events.penalty_minutes,
    events.reason,
    events.secondary_reason,

    events._loaded_at
from events
{% if is_incremental() %}
    inner join watermark on events._loaded_at > watermark.loaded_through
{% endif %}
