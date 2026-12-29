-- A table because its joins and window functions are costly to repeat for every test.
{{ config(materialized='table') }}

with events as (

    select * from {{ ref('stg_nhl__events') }}

),

games as (

    select * from {{ ref('stg_nhl__games') }}

),

situations as (

    select
        events.event_id,
        events.game_id,
        events.sort_order,
        -- Null when the event belongs to no team, such as a stoppage.
        events.event_owner_team_id = games.home_team_id as is_home_event,
        events.event_type = 'goal' and events.period_type != 'SO' as is_scoreboard_goal,
        -- situation_code: away goalie, away skaters, home skaters, home goalie (ADR 0003).
        cast(substr(events.situation_code, 1, 1) as integer) as away_goalies,
        cast(substr(events.situation_code, 2, 1) as integer) as away_skaters,
        cast(substr(events.situation_code, 3, 1) as integer) as home_skaters,
        cast(substr(events.situation_code, 4, 1) as integer) as home_goalies
    from events
    inner join games on events.game_id = games.game_id

),

-- The score when the event happened, so a goal does not count toward itself.
scores as (

    select
        event_id,
        coalesce(sum(cast(is_scoreboard_goal and is_home_event as integer)) over earlier, 0)
            as home_score_before,
        coalesce(sum(cast(is_scoreboard_goal and not is_home_event as integer)) over earlier, 0)
            as away_score_before
    from situations
    window earlier as (
        partition by game_id
        order by sort_order
        rows between unbounded preceding and 1 preceding
    )

),

-- The same facts from the point of view of the team the event belongs to.
team_view as (

    select
        situations.event_id,
        situations.is_home_event,
        situations.home_goalies,
        situations.home_skaters,
        situations.away_goalies,
        situations.away_skaters,
        scores.home_score_before,
        scores.away_score_before,
        case
            when situations.is_home_event then situations.home_skaters
            when not situations.is_home_event then situations.away_skaters
        end as team_skaters,
        case
            when situations.is_home_event then situations.away_skaters
            when not situations.is_home_event then situations.home_skaters
        end as opponent_skaters,
        case
            when situations.is_home_event then situations.home_goalies
            when not situations.is_home_event then situations.away_goalies
        end as team_goalies,
        case
            when situations.is_home_event then situations.away_goalies
            when not situations.is_home_event then situations.home_goalies
        end as opponent_goalies,
        case
            when situations.is_home_event then scores.home_score_before - scores.away_score_before
            when not situations.is_home_event
                then scores.away_score_before - scores.home_score_before
        end as score_differential
    from situations
    inner join scores on situations.event_id = scores.event_id

)

select
    -- keys
    events.event_id,
    events.game_id,
    events.game_event_id,
    games.season_id,
    games.game_type_id,
    games.game_date,
    games.home_team_id,
    games.away_team_id,
    events.event_owner_team_id,
    case
        when team_view.is_home_event then games.away_team_id
        when not team_view.is_home_event then games.home_team_id
    end as opponent_team_id,
    team_view.is_home_event,
    events.event_type_id,
    events.event_type,

    -- when
    events.sort_order,
    events.period_number,
    events.period_type,
    events.period_seconds_elapsed,
    events.period_seconds_remaining,
    case
        when events.period_type = 'SO' then 3900
        else (events.period_number - 1) * 1200 + events.period_seconds_elapsed
    end as game_seconds_elapsed,

    -- strength
    events.situation_code,
    team_view.home_skaters,
    team_view.away_skaters,
    team_view.home_goalies = 1 as is_home_goalie_in_net,
    team_view.away_goalies = 1 as is_away_goalie_in_net,
    {{ strength_state(
        'team_view.team_skaters',
        'team_view.opponent_skaters',
        'team_view.team_goalies',
        'team_view.opponent_goalies'
    ) }} as strength_state,
    case
        when team_view.is_home_event is null then null
        when events.period_type = 'SO' then 'shootout'
        when team_view.team_skaters + team_view.opponent_skaters = 1 then 'penalty_shot'
        when team_view.team_goalies + team_view.opponent_goalies < 2 then 'empty_net'
        when team_view.team_skaters = team_view.opponent_skaters then 'even_strength'
        when team_view.team_skaters > team_view.opponent_skaters then 'power_play'
        when team_view.team_skaters < team_view.opponent_skaters then 'short_handed'
    end as strength_category,
    team_view.opponent_goalies = 0 as is_opponent_net_empty,

    -- score before the event
    team_view.home_score_before,
    team_view.away_score_before,
    team_view.score_differential,
    case
        when team_view.score_differential > 0 then 'leading'
        when team_view.score_differential = 0 then 'tied'
        when team_view.score_differential < 0 then 'trailing'
    end as score_state,

    -- where
    events.zone_code,
    events.home_team_defending_side,
    events.x_coord,
    events.y_coord,
    {{ normalize_coords(
        'events.x_coord',
        'events.y_coord',
        'team_view.is_home_event',
        'events.home_team_defending_side'
    ) }},

    -- players and details
    events.shot_type,
    events.shooting_player_id,
    events.scoring_player_id,
    events.assist1_player_id,
    events.assist2_player_id,
    events.goalie_in_net_id,
    events.blocking_player_id,
    events.faceoff_winning_player_id,
    events.faceoff_losing_player_id,
    events.hitting_player_id,
    events.hittee_player_id,
    events.puck_player_id,
    events.penalty_player_id,
    events.penalty_drawn_by_player_id,
    events.penalty_served_by_player_id,
    events.penalty_type_code,
    events.penalty_description,
    events.penalty_minutes,
    events.reason,
    events.secondary_reason,
    events._loaded_at
from events
inner join games on events.game_id = games.game_id
inner join team_view on events.event_id = team_view.event_id
