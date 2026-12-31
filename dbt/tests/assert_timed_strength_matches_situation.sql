-- Between line changes, 5v5 worked out from shifts must agree with the situation code on
-- each event. Charts have small errors, so a game fails only if more than 5% of its
-- events disagree (ADR 0021). The worst of the first 4,817 games had 2.3%.
with events as (

    select * from {{ ref('int_events__enriched') }}

),

stretches as (

    select * from {{ ref('int_strength__timed') }}

),

compared as (

    select
        events.game_id,
        stretches.is_5v5 = (
            events.home_skaters = 5
            and events.away_skaters = 5
            and events.is_home_goalie_in_net
            and events.is_away_goalie_in_net
        ) as is_match
    from events
    inner join stretches
        on
            events.game_id = stretches.game_id
            and events.period_number = stretches.period_number
            and events.period_seconds_elapsed > stretches.start_seconds
            and events.period_seconds_elapsed < stretches.end_seconds
    where
        events.period_type != 'SO'
        -- A penalty shot has one skater, but the charts still list everyone.
        and events.home_skaters + events.away_skaters > 1

)

select
    game_id,
    count(*) as events_checked,
    count(*) filter (where not is_match) as events_disagreeing
from compared
group by 1
having count(*) filter (where not is_match) > 0.05 * count(*)
