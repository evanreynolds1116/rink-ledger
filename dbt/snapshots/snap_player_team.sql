{% snapshot snap_player_team %}

{{
    config(
        unique_key='player_id',
        strategy='check',
        check_cols=['team_abbrev'],
        updated_at='roster_loaded_at',
        hard_deletes='invalidate'
    )
}}

    with rosters as (

        select * from {{ ref('stg_nhl__rosters') }}

    ),

    current_season as (

        select max(season_id) as season_id
        from rosters

    )

    select
        rosters.player_id,
        rosters.team_abbrev,
        rosters.season_id,
        rosters._loaded_at as roster_loaded_at
    from rosters
    inner join current_season on rosters.season_id = current_season.season_id
    -- Mid-trade, a player can be on two rosters. The one that changed last is right.
    qualify
        row_number() over (
            partition by rosters.player_id
            order by rosters._loaded_at desc, rosters.team_abbrev asc
        ) = 1

{% endsnapshot %}
