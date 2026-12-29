-- No team can have more than six skaters on the ice. Charts have rare errors around line
-- changes, so a game fails only if it happens at more than two events (ADR 0009).
with on_ice as (

    select * from {{ ref('int_events__players_on_ice') }}

),

crowded_events as (

    select
        game_id,
        event_id,
        team_id,
        count(*) as skaters
    from on_ice
    group by 1, 2, 3
    having count(*) > 6

)

select
    game_id,
    count(distinct event_id) as crowded_events,
    max(skaters) as most_skaters
from crowded_events
group by 1
having count(distinct event_id) > 2
