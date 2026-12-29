-- Skaters found from shifts must agree with the count in the play-by-play
-- situation code. Charts have small errors, so a game fails only if more than 10%
-- of its events disagree (ADR 0009). Games without a shift chart are not checked.
with events as (

    select * from {{ ref('int_events__enriched') }}

),

on_ice as (

    select * from {{ ref('int_events__players_on_ice') }}

),

charted_games as (

    select distinct game_id from {{ ref('int_shifts__cleaned') }}

),

skaters as (

    select
        event_id,
        count(*) filter (where is_event_team) as team_skaters,
        count(*) filter (where not is_event_team) as opponent_skaters
    from on_ice
    group by 1

),

compared as (

    select
        events.game_id,
        coalesce(skaters.team_skaters, 0)
        = case when events.is_home_event then events.home_skaters else events.away_skaters end
        and coalesce(skaters.opponent_skaters, 0)
        = case when events.is_home_event then events.away_skaters else events.home_skaters end
            as is_match
    from events
    inner join charted_games on events.game_id = charted_games.game_id
    left join skaters on events.event_id = skaters.event_id
    where
        events.event_owner_team_id is not null
        and events.strength_category not in ('shootout', 'penalty_shot')

)

select
    game_id,
    count(*) as events_checked,
    count(*) filter (where not is_match) as events_disagreeing
from compared
group by 1
having count(*) filter (where not is_match) > 0.1 * count(*)
