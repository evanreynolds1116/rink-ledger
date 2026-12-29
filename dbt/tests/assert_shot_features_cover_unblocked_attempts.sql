-- int_shots__features must hold exactly the unblocked attempts outside the shootout,
-- with the same goals.
with features as (

    select * from {{ ref('int_shots__features') }}

),

attempts as (

    select * from {{ ref('fct_shot_attempts') }}

),

unblocked as (

    select
        event_id,
        is_goal
    from attempts
    where is_unblocked_attempt and strength_category != 'shootout'

)

select coalesce(features.event_id, unblocked.event_id) as event_id
from features
full outer join unblocked on features.event_id = unblocked.event_id
where
    features.event_id is null
    or unblocked.event_id is null
    or features.is_goal != unblocked.is_goal
