with source as (

    select * from {{ source('nhl', 'schedule') }}

),

days as (

    select
        _loaded_at,
        unnest(cast(payload -> '$.gameWeek' as json[])) as game_day
    from source

),

games as (

    select
        _loaded_at,
        cast(game_day ->> '$.date' as date) as game_date,
        unnest(cast(game_day -> '$.games' as json[])) as game
    from days

),

renamed as (

    select
        cast(game ->> '$.id' as bigint) as game_id,
        cast(game ->> '$.season' as integer) as season_id,
        cast(game ->> '$.gameType' as integer) as game_type_id,
        game_date,
        cast(game ->> '$.startTimeUTC' as timestamp) as start_time_utc,
        game ->> '$.gameState' as game_state,
        game ->> '$.gameScheduleState' as schedule_state,
        game ->> '$.gameOutcome.lastPeriodType' as last_period_type,
        game ->> '$.venue.default' as venue_name,
        game ->> '$.venueTimezone' as venue_timezone,
        cast(game ->> '$.neutralSite' as boolean) as is_neutral_site,
        cast(game ->> '$.homeTeam.id' as integer) as home_team_id,
        game ->> '$.homeTeam.abbrev' as home_team_abbrev,
        game ->> '$.homeTeam.placeName.default' as home_team_place_name,
        game ->> '$.homeTeam.commonName.default' as home_team_common_name,
        cast(game ->> '$.homeTeam.score' as integer) as home_score,
        cast(game ->> '$.awayTeam.id' as integer) as away_team_id,
        game ->> '$.awayTeam.abbrev' as away_team_abbrev,
        game ->> '$.awayTeam.placeName.default' as away_team_place_name,
        game ->> '$.awayTeam.commonName.default' as away_team_common_name,
        cast(game ->> '$.awayTeam.score' as integer) as away_score,
        _loaded_at
    from games

),

-- Fetched weeks overlap, so a game can appear in several schedule responses.
latest as (

    select *
    from renamed
    qualify row_number() over (partition by game_id order by _loaded_at desc, game_date desc) = 1

)

select * from latest
