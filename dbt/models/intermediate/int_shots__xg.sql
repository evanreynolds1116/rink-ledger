{{ config(materialized='table') }}

with features as (

    select * from {{ ref('int_shots__features') }}

),

coefficients as (

    select * from {{ ref('xg_coefficients') }}

),

-- One row, with a column for each coefficient. A missing one makes every xG null, which
-- fails a test.
model as (

    select
        max(coefficient) filter (where term = 'intercept') as intercept,
        max(coefficient) filter (where term = 'distance_feet') as distance_feet,
        max(coefficient) filter (where term = 'feet_inside_crease') as feet_inside_crease,
        max(coefficient) filter (where term = 'angle_degrees') as angle_degrees,
        max(coefficient) filter (where term = 'is_snap') as is_snap,
        max(coefficient) filter (where term = 'is_slap') as is_slap,
        max(coefficient) filter (where term = 'is_backhand') as is_backhand,
        max(coefficient) filter (where term = 'is_deflected') as is_deflected,
        max(coefficient) filter (where term = 'is_other_type') as is_other_type,
        max(coefficient) filter (where term = 'is_rebound') as is_rebound,
        max(coefficient) filter (where term = 'is_quick_follow_up') as is_quick_follow_up,
        max(coefficient) filter (where term = 'is_rush') as is_rush,
        max(coefficient) filter (where term = 'is_power_play') as is_power_play
    from coefficients

),

-- A wrist shot at even strength adds nothing to the intercept.
scored as (

    select
        features.event_id,
        features.game_id,
        features.is_goal,
        features.is_xg_eligible,
        model.intercept
        + model.distance_feet * features.distance_feet
        + model.feet_inside_crease * features.feet_inside_crease
        + model.angle_degrees * features.angle_degrees
        + case features.shot_type_group
            when 'wrist' then 0
            when 'snap' then model.is_snap
            when 'slap' then model.is_slap
            when 'backhand' then model.is_backhand
            when 'deflected' then model.is_deflected
            when 'other' then model.is_other_type
        end
        + model.is_rebound * cast(features.is_rebound as integer)
        + model.is_quick_follow_up * cast(features.is_quick_follow_up as integer)
        + model.is_rush * cast(features.is_rush as integer)
        + model.is_power_play * cast(features.strength_category = 'power_play' as integer)
            as log_odds,
        features._loaded_at
    from features
    cross join model

)

select
    event_id,
    game_id,
    is_goal,
    is_xg_eligible,
    case when is_xg_eligible then 1 / (1 + exp(-log_odds)) end as xg,
    _loaded_at
from scored
