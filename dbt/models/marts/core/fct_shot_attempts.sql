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

    select * from {{ ref('fct_events') }}

),

event_types as (

    select * from {{ ref('dim_event_type') }}

),

expected_goals as (

    select * from {{ ref('int_shots__xg') }}

)

select
    -- keys
    events.event_id,
    events.game_id,
    events.game_date,
    events.season_id,
    events.game_type_id,
    events.event_type_id,
    events.team_id,
    events.opponent_team_id,
    events.is_home_event,
    -- The API names the shooter differently on goals.
    coalesce(events.shooting_player_id, events.scoring_player_id) as shooter_player_id,
    events.goalie_in_net_id,
    events.blocking_player_id,

    -- outcome (ADR 0006)
    case
        when event_types.is_goal then 'goal'
        when event_types.is_on_goal then 'saved'
        when event_types.is_unblocked_attempt then 'missed'
        else 'blocked'
    end as funnel_stage,
    event_types.is_unblocked_attempt,
    event_types.is_on_goal,
    event_types.is_goal,
    -- The boxscore counts no shot for a goal without a shot type, or in a shootout.
    event_types.is_on_goal
    and events.shot_type is not null
    and events.period_type != 'SO' as is_official_shot_on_goal,
    not event_types.is_unblocked_attempt
    and coalesce(events.reason = 'teammate-blocked', false) as is_blocked_by_teammate,
    case when event_types.is_unblocked_attempt then events.reason end as miss_reason,

    -- when
    events.sort_order,
    events.period_number,
    events.period_type,
    events.period_seconds_elapsed,
    events.game_seconds_elapsed,

    -- situation
    events.strength_state,
    events.strength_category,
    events.is_opponent_net_empty,
    events.score_differential,
    events.score_state,

    -- shot
    events.shot_type,
    events.x_coord_attacking,
    events.y_coord_attacking,
    -- Null for blocked shots, and those the model does not cover (ADR 0014).
    expected_goals.xg,

    events._loaded_at
from events
inner join event_types on events.event_type_id = event_types.event_type_id
left join expected_goals on events.event_id = expected_goals.event_id
{% if is_incremental() %}
    inner join watermark on events._loaded_at > watermark.loaded_through
{% endif %}
where event_types.is_shot_attempt
