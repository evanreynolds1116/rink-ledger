with events as (

    select * from {{ ref('stg_nhl__events') }}

),

goals as (

    select
        event_id,
        game_id,
        period_number,
        period_type,
        period_seconds_elapsed,
        event_owner_team_id as scoring_team_id,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id,
        goalie_in_net_id,
        _loaded_at
    from events
    where event_type = 'goal'

)

select * from goals
