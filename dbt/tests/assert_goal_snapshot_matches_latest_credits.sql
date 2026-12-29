-- The open rows of snap_goal_credits must be exactly the goals in the latest version of
-- each game, with the same credits.
with snapshot_rows as (

    select * from {{ ref('snap_goal_credits') }}

),

goal_credits as (

    select * from {{ ref('stg_nhl__goal_credits') }}

),

open_rows as (

    select
        event_id,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id
    from snapshot_rows
    where dbt_valid_to is null

),

latest as (

    select
        event_id,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id
    from goal_credits
    where period_type != 'SO'

)

select
    coalesce(latest.event_id, open_rows.event_id) as event_id,
    latest.scoring_player_id,
    open_rows.scoring_player_id as snapshot_scoring_player_id
from latest
full outer join open_rows on latest.event_id = open_rows.event_id
where
    latest.event_id is null
    or open_rows.event_id is null
    or latest.scoring_player_id is distinct from open_rows.scoring_player_id
    or latest.assist1_player_id is distinct from open_rows.assist1_player_id
    or latest.assist2_player_id is distinct from open_rows.assist2_player_id
