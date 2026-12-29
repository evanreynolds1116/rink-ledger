{% snapshot snap_goal_credits %}

{{
    config(
        unique_key='event_id',
        strategy='check',
        check_cols=['scoring_player_id', 'assist1_player_id', 'assist2_player_id'],
        updated_at='game_loaded_at',
        hard_deletes='invalidate'
    )
}}

    with goal_credits as (

        select * from {{ ref('stg_nhl__goal_credits') }}

    )

    select
        event_id,
        game_id,
        scoring_team_id,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id,
        _loaded_at as game_loaded_at
    from goal_credits
    -- Shootout goals do not count in a player's totals (ADR 0013).
    where period_type != 'SO'

{% endsnapshot %}
