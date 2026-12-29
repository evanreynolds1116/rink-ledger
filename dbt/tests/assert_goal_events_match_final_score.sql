-- Goals counted from fct_events must equal the boxscore final score for each team.
-- Shootout goals are left out, and the shootout winner's final score includes
-- one extra goal (ADR 0001).
with events as (

    select * from {{ ref('fct_events') }}

),

event_types as (

    select * from {{ ref('dim_event_type') }}

),

boxscores as (

    select * from {{ ref('stg_nhl__boxscores') }}

),

goals_by_team as (

    select
        events.game_id,
        events.team_id,
        count(*) as goals
    from events
    inner join event_types on events.event_type_id = event_types.event_type_id
    where event_types.is_goal and events.period_type != 'SO'
    group by 1, 2

),

final_scores as (

    select
        game_id,
        home_team_id,
        away_team_id,
        home_score,
        away_score,
        if(last_period_type = 'SO' and home_score > away_score, 1, 0) as home_shootout_win,
        if(last_period_type = 'SO' and away_score > home_score, 1, 0) as away_shootout_win
    from boxscores

),

compared as (

    select
        final_scores.game_id,
        final_scores.home_score,
        final_scores.away_score,
        coalesce(home_goals.goals, 0) + final_scores.home_shootout_win as home_goals_from_events,
        coalesce(away_goals.goals, 0) + final_scores.away_shootout_win as away_goals_from_events
    from final_scores
    left join goals_by_team as home_goals
        on
            final_scores.game_id = home_goals.game_id
            and final_scores.home_team_id = home_goals.team_id
    left join goals_by_team as away_goals
        on
            final_scores.game_id = away_goals.game_id
            and final_scores.away_team_id = away_goals.team_id

)

select *
from compared
where home_score != home_goals_from_events or away_score != away_goals_from_events
