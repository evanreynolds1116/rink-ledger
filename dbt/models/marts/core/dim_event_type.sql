with event_types as (

    select * from {{ ref('nhl_event_types') }}

)

select
    event_type_id,
    event_type,
    is_shot_attempt,
    is_unblocked_attempt,
    is_on_goal,
    is_goal
from event_types
