-- Two independent fields must agree on which end an event was in: the turned
-- coordinates (from the rink side) and zone_code. A wrong rink side turns a whole
-- period around, so a period fails if more than 10% of its events, and at least
-- two, disagree. The league mislabels the zone on a few single shots.
-- Left out (ADR 0004): blocked shots, whose zone_code is from the blocking team's
-- side, and giveaways and takeaways, whose zones are unreliable in 2024-25.
with events as (

    select * from {{ ref('int_events__enriched') }}

),

periods as (

    select
        game_id,
        period_number,
        count(*) as events_checked,
        count(*) filter (where (zone_code = 'O') != (x_coord_attacking > 0)) as events_disagreeing
    from events
    where
        event_type not in ('blocked-shot', 'giveaway', 'takeaway')
        and zone_code in ('O', 'D')
        and x_coord_attacking != 0
    group by 1, 2

)

select
    game_id,
    period_number,
    events_checked,
    events_disagreeing
from periods
where events_disagreeing >= 2 and events_disagreeing > 0.1 * events_checked
