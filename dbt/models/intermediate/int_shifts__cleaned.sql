{{ config(materialized='table') }}

with charts as (

    select * from {{ ref('stg_nhl__shifts') }}

),

reports as (

    select * from {{ ref('stg_nhl__shift_reports') }}

),

player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

charted_games as (

    select distinct game_id from charts

),

-- Reports have sweater numbers instead of player ids. They are used only for games the
-- API has no chart for (ADR 0012).
report_shifts as (

    select
        reports.game_id,
        player_games.player_id,
        player_games.team_id,
        reports.period_number,
        reports.start_seconds,
        reports.end_seconds,
        reports._loaded_at
    from reports
    inner join player_games
        on
            reports.game_id = player_games.game_id
            and reports.is_home = player_games.is_home
            and reports.sweater_number = player_games.sweater_number
    left join charted_games on reports.game_id = charted_games.game_id
    where charted_games.game_id is null

),

shifts as (

    select
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        'api' as shift_source,
        _loaded_at
    from charts
    union all
    select
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        'report' as shift_source,
        _loaded_at
    from report_shifts

),

-- The latest second any of the player's earlier shifts in the period reached.
ordered as (

    select
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        shift_source,
        max(end_seconds) over (
            partition by game_id, player_id, period_number
            order by start_seconds, end_seconds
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
        game_id,
        player_id,
        team_id,
        period_number,
        start_seconds,
        end_seconds,
        shift_source,
        sum(cast(coalesce(start_seconds >= covered_until, true) as integer)) over (
            partition by game_id, player_id, period_number
            order by start_seconds, end_seconds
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
        any_value(shift_source) as shift_source,
        min(start_seconds) as start_seconds,
        max(end_seconds) as end_seconds,
        count(*) as charted_rows,
        max(_loaded_at) as _loaded_at
    from numbered
    group by 1, 2, 3, 4, 5

),

numbered_in_game as (

    select
        game_id,
        player_id,
        team_id,
        row_number() over (
            partition by game_id, player_id
            order by period_number, start_seconds
        ) as shift_number,
        period_number,
        start_seconds,
        end_seconds,
        charted_rows,
        shift_source,
        _loaded_at
    from merged

)

select
    numbered_in_game.game_id
    || '-' || numbered_in_game.player_id
    || '-' || numbered_in_game.shift_number as shift_id,
    numbered_in_game.game_id,
    numbered_in_game.player_id,
    numbered_in_game.team_id,
    player_games.position_code = 'G' as is_goalie,
    numbered_in_game.shift_number,
    numbered_in_game.period_number,
    numbered_in_game.start_seconds,
    numbered_in_game.end_seconds,
    numbered_in_game.end_seconds - numbered_in_game.start_seconds as duration_seconds,
    numbered_in_game.charted_rows,
    numbered_in_game.shift_source,
    numbered_in_game._loaded_at
from numbered_in_game
left join player_games
    on
        numbered_in_game.game_id = player_games.game_id
        and numbered_in_game.player_id = player_games.player_id
