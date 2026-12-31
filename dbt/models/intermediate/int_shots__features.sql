{{ config(materialized='table') }}

with events as (

    select * from {{ ref('int_events__enriched') }}

),

sequenced as (

    select
        event_id,
        game_id,
        event_owner_team_id,
        event_type,
        period_type,
        strength_category,
        is_opponent_net_empty,
        shot_type,
        shooting_player_id,
        scoring_player_id,
        goalie_in_net_id,
        x_coord_attacking,
        y_coord_attacking,
        lag(event_type) over play as previous_event_type,
        lag(event_owner_team_id) over play as previous_team_id,
        lag(x_coord_attacking) over play as previous_x_coord_attacking,
        period_seconds_elapsed - lag(period_seconds_elapsed) over play as seconds_since_previous,
        _loaded_at
    from events
    -- A delayed penalty is a signal, not something that happened to the puck.
    where event_type != 'delayed-penalty'
    window play as (partition by game_id, period_number order by sort_order)

),

shots as (

    select
        event_id,
        game_id,
        event_owner_team_id as team_id,
        coalesce(shooting_player_id, scoring_player_id) as shooter_player_id,
        goalie_in_net_id,
        strength_category,
        event_type = 'goal' as is_goal,
        shot_type is not null
        and strength_category != 'penalty_shot'
        and not is_opponent_net_empty as is_xg_eligible,
        89 - x_coord_attacking as feet_in_front_of_net,
        y_coord_attacking as feet_to_side_of_net,
        case
            when shot_type in ('wrist', 'snap', 'slap', 'backhand') then shot_type
            when shot_type in ('tip-in', 'deflected') then 'deflected'
            else 'other'
        end as shot_type_group,
        previous_event_type,
        seconds_since_previous,
        previous_team_id = event_owner_team_id as is_previous_own,
        -- The previous event's position, from the shooting team's side.
        case
            when previous_team_id = event_owner_team_id then previous_x_coord_attacking
            else -previous_x_coord_attacking
        end as previous_x,
        _loaded_at
    from sequenced
    where event_type in ('goal', 'shot-on-goal', 'missed-shot') and period_type != 'SO'

),

located as (

    select
        event_id,
        game_id,
        team_id,
        shooter_player_id,
        goalie_in_net_id,
        strength_category,
        is_goal,
        is_xg_eligible,
        sqrt(power(feet_in_front_of_net, 2) + power(feet_to_side_of_net, 2)) as distance_feet,
        degrees(atan2(abs(feet_to_side_of_net), feet_in_front_of_net)) as angle_degrees,
        shot_type_group,
        previous_event_type,
        seconds_since_previous,
        is_previous_own,
        previous_x,
        _loaded_at
    from shots

)

select
    event_id,
    game_id,
    team_id,
    shooter_player_id,
    goalie_in_net_id,
    strength_category,
    is_goal,
    is_xg_eligible,
    distance_feet,
    -- The crease reaches 6 feet from the center of the net (ADR 0022).
    greatest(6 - distance_feet, 0) as feet_inside_crease,
    angle_degrees,
    shot_type_group,
    seconds_since_previous,
    coalesce(
        is_previous_own
        and previous_event_type in ('goal', 'shot-on-goal', 'missed-shot', 'blocked-shot')
        and seconds_since_previous <= 1,
        false
    ) as is_quick_follow_up,
    coalesce(
        is_previous_own
        and previous_event_type in ('goal', 'shot-on-goal', 'missed-shot', 'blocked-shot')
        and seconds_since_previous between 2 and 4,
        false
    ) as is_rebound,
    -- The offensive zone starts at the blue line, 25 feet from center ice.
    coalesce(
        previous_event_type != 'faceoff'
        and previous_x < 25
        and seconds_since_previous between 5 and 10,
        false
    ) as is_rush,
    _loaded_at
from located
