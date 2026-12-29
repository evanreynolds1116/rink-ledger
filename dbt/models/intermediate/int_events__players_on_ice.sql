{{ config(materialized='table') }}

with events as (

    select * from {{ ref('int_events__enriched') }}

),

shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

team_events as (

    select
        event_id,
        game_id,
        event_type,
        event_owner_team_id,
        period_number,
        period_seconds_elapsed
    from events
    -- Stoppages belong to no team, and a shootout has no shifts.
    where event_owner_team_id is not null and period_type != 'SO'

),

skater_shifts as (

    select
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds
    from shifts
    where not is_goalie

)

select
    team_events.event_id || '-' || skater_shifts.player_id as event_player_id,
    team_events.event_id,
    team_events.game_id,
    skater_shifts.player_id,
    skater_shifts.team_id,
    skater_shifts.team_id = team_events.event_owner_team_id as is_event_team
from team_events
inner join skater_shifts
    on
        team_events.game_id = skater_shifts.game_id
        and team_events.period_number = skater_shifts.period_number
        and {{ is_on_ice(
            'team_events.event_type',
            'team_events.period_seconds_elapsed',
            'skater_shifts.start_seconds',
            'skater_shifts.end_seconds'
        ) }}
