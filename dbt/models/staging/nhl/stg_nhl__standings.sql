with source as (

    select * from {{ source('nhl', 'standings') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by standings_date order by _loaded_at desc) = 1

),

teams as (

    select
        standings_date,
        _loaded_at,
        unnest(json_extract(payload, '$.standings[*]')) as team
    from latest

),

renamed as (

    select
        strftime(standings_date, '%Y-%m-%d') || '-' || (team ->> '$.teamAbbrev.default')
            as standings_team_id,
        standings_date,
        cast(team ->> '$.seasonId' as integer) as season_id,
        team ->> '$.teamAbbrev.default' as team_abbrev,
        team ->> '$.conferenceName' as conference,
        team ->> '$.divisionName' as division,
        cast(team ->> '$.gamesPlayed' as integer) as games_played,
        cast(team ->> '$.wins' as integer) as wins,
        cast(team ->> '$.losses' as integer) as losses,
        cast(team ->> '$.otLosses' as integer) as overtime_losses,
        cast(team ->> '$.points' as integer) as points,
        cast(team ->> '$.goalFor' as integer) as goals_for,
        cast(team ->> '$.goalAgainst' as integer) as goals_against,
        cast(team ->> '$.leagueSequence' as integer) as league_rank,
        _loaded_at
    from teams

)

select * from renamed
