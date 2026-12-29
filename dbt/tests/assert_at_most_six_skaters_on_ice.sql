-- No team can have more than six skaters on the ice.
with on_ice as (

    select * from {{ ref('int_events__players_on_ice') }}

)

select
    event_id,
    team_id,
    count(*) as skaters
from on_ice
group by 1, 2
having count(*) > 6
