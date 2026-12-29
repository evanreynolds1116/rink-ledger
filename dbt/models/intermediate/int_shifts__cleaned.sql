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

-- Reports are loaded only for games whose chart is missing or wrong, so where both
-- teams' reports are here, they are the better source (ADR 0012).
report_games as (

    select game_id
    from reports
    group by 1
    having count(distinct is_home) = 2

),

-- Reports have sweater numbers instead of player ids.
report_shifts as (

    select
        reports.game_id,
        player_games.player_id,
        reports.period_number,
        reports.start_seconds,
        reports.end_seconds,
        reports._loaded_at
    from reports
    inner join report_games on reports.game_id = report_games.game_id
    inner join player_games
        on
            reports.game_id = player_games.game_id
            and reports.is_home = player_games.is_home
            and reports.sweater_number = player_games.sweater_number

),

chart_shifts as (

    select
        charts.game_id,
        charts.player_id,
        charts.period_number,
        charts.start_seconds,
        charts.end_seconds,
        charts._loaded_at
    from charts
    left join report_games on charts.game_id = report_games.game_id
    where report_games.game_id is null

),

combined as (

    select
        game_id,
        player_id,
        period_number,
        start_seconds,
        end_seconds,
        'api' as shift_source,
        _loaded_at
    from chart_shifts
    union all
    select
        game_id,
        player_id,
        period_number,
        start_seconds,
        end_seconds,
        'report' as shift_source,
        _loaded_at
    from report_shifts

),

-- Leaves out anyone who did not dress. A chart can hold another game's players
-- (ADR 0009).
shifts as (

    select
        combined.game_id,
        combined.player_id,
        player_games.team_id,
        player_games.position_code = 'G' as is_goalie,
        combined.period_number,
        combined.start_seconds,
        combined.end_seconds,
        combined.shift_source,
        combined._loaded_at
    from combined
    inner join player_games
        on
            combined.game_id = player_games.game_id
            and combined.player_id = player_games.player_id

),

-- The latest second any of the player's earlier shifts in the period reached.
ordered as (

    select
        game_id,
        player_id,
        team_id,
        is_goalie,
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
        is_goalie,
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
        is_goalie,
        period_number,
        shift_in_period,
        any_value(shift_source) as shift_source,
        min(start_seconds) as start_seconds,
        max(end_seconds) as end_seconds,
        count(*) as charted_rows,
        max(_loaded_at) as _loaded_at
    from numbered
    group by 1, 2, 3, 4, 5, 6

),

numbered_in_game as (

    select
        game_id,
        player_id,
        team_id,
        is_goalie,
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
    game_id || '-' || player_id || '-' || shift_number as shift_id,
    game_id,
    player_id,
    team_id,
    is_goalie,
    shift_number,
    period_number,
    start_seconds,
    end_seconds,
    end_seconds - start_seconds as duration_seconds,
    charted_rows,
    shift_source,
    _loaded_at
from numbered_in_game
