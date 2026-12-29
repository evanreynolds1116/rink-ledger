{{ config(materialized='table') }}

with shifts as (

    select * from {{ ref('stg_nhl__shifts') }}

),

player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

-- The latest second any of the player's earlier shifts in the period reached.
ordered as (

    select
        shift_id,
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        max(end_seconds) over (
            partition by game_id, player_id, period_number
            order by start_seconds, end_seconds, shift_id
            rows between unbounded preceding and 1 preceding
        ) as covered_until,
        _loaded_at
    from shifts
    where end_seconds > start_seconds

),

-- A shift that starts before the last one ended is the same time on ice, charted
-- twice. One that starts exactly when it ended is a new shift.
numbered as (

    select
        shift_id,
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        sum(cast(coalesce(start_seconds >= covered_until, true) as integer)) over (
            partition by game_id, player_id, period_number
            order by start_seconds, end_seconds, shift_id
        ) as shift_in_period,
        _loaded_at
    from ordered

),

merged as (

    select
        game_id,
        player_id,
        team_id,
        period_number,
        shift_in_period,
        min(shift_id) as shift_id,
        min(start_seconds) as start_seconds,
        max(end_seconds) as end_seconds,
        count(*) as charted_rows,
        max(_loaded_at) as _loaded_at
    from numbered
    group by 1, 2, 3, 4, 5

)

select
    merged.shift_id,
    merged.game_id,
    merged.player_id,
    merged.team_id,
    player_games.position_code = 'G' as is_goalie,
    row_number() over (
        partition by merged.game_id, merged.player_id
        order by merged.period_number, merged.start_seconds
    ) as shift_number,
    merged.period_number,
    merged.start_seconds,
    merged.end_seconds,
    merged.end_seconds - merged.start_seconds as duration_seconds,
    merged.charted_rows,
    merged._loaded_at
from merged
left join player_games
    on
        merged.game_id = player_games.game_id
        and merged.player_id = player_games.player_id
