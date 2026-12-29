-- Each stage of the funnel contains the next: a goal is on goal, and a shot on
-- goal is unblocked. That guarantees goals <= on goal <= unblocked <= attempts.
with attempts as (

    select * from {{ ref('fct_shot_attempts') }}

)

select
    event_id,
    funnel_stage,
    is_unblocked_attempt,
    is_on_goal,
    is_goal
from attempts
where
    (is_goal and not is_on_goal)
    or (is_on_goal and not is_unblocked_attempt)
    or (funnel_stage = 'goal') != is_goal
    or (funnel_stage = 'blocked') = is_unblocked_attempt
