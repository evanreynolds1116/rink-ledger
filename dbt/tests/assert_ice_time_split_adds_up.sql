-- A player's ice time over every strength must be exactly the time in their shifts.
with shifts as (

    select * from {{ ref('int_shifts__cleaned') }}

),

ice_time as (

    select * from {{ ref('int_ice_time__split') }}

),

shift_time as (

    select
        game_id,
        player_id,
        sum(duration_seconds) as shift_seconds
    from shifts
    group by 1, 2

),

split_time as (

    select
        game_id,
        player_id,
        sum(toi_seconds) as split_seconds
    from ice_time
    group by 1, 2

)

select
    coalesce(shift_time.game_id, split_time.game_id) as game_id,
    coalesce(shift_time.player_id, split_time.player_id) as player_id,
    shift_time.shift_seconds,
    split_time.split_seconds
from shift_time
full outer join split_time
    on
        shift_time.game_id = split_time.game_id
        and shift_time.player_id = split_time.player_id
where shift_time.shift_seconds is distinct from split_time.split_seconds
