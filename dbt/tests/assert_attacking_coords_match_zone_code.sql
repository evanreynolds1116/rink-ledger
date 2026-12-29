-- Two independent fields must agree on which end an event was in: the turned
-- coordinates (from the rink side) and zone_code. Blocked shots are left out
-- because their zone_code is from the blocking team's side (ADR 0004).
with events as (

    select * from {{ ref('int_events__enriched') }}

)

select
    event_id,
    event_type,
    zone_code,
    x_coord_attacking
from events
where
    event_type != 'blocked-shot'
    and (
        (zone_code = 'O' and x_coord_attacking < 0)
        or (zone_code = 'D' and x_coord_attacking > 0)
    )
