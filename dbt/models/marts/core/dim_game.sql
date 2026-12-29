with games as (

    select * from {{ ref('stg_nhl__games') }}

),

-- Regular season and playoffs, the same games the loader pulls (ADR 0002).
league_games as (

    select
        game_id,
        season_id,
        game_type_id,
        case game_type_id when 2 then 'regular_season' when 3 then 'playoffs' end as game_type,
        game_date,
        start_time_utc,
        venue_name,
        venue_timezone,
        is_neutral_site,
        schedule_state,
        home_team_id,
        away_team_id,
        home_score,
        away_score,
        last_period_type,
        game_state in ('FINAL', 'OFF') as is_finished
    from games
    where game_type_id in (2, 3)

)

select
    game_id,
    season_id,
    game_type_id,
    game_type,
    game_date,
    start_time_utc,
    venue_name,
    venue_timezone,
    is_neutral_site,
    schedule_state,
    is_finished,
    home_team_id,
    away_team_id,
    case when is_finished then home_score end as home_score,
    case when is_finished then away_score end as away_score,
    case
        when not is_finished then null
        when home_score > away_score then home_team_id
        when away_score > home_score then away_team_id
    end as winning_team_id,
    case when is_finished then last_period_type end as last_period_type,
    case when is_finished then last_period_type in ('OT', 'SO') end as went_to_overtime,
    case when is_finished then last_period_type = 'SO' end as went_to_shootout
from league_games
