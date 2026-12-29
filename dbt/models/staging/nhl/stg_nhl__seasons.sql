with source as (

    select * from {{ source('nhl', 'schedule') }}

),

renamed as (

    select
        cast(payload ->> '$.preSeasonStartDate' as date) as preseason_start_date,
        cast(payload ->> '$.regularSeasonStartDate' as date) as regular_season_start_date,
        cast(payload ->> '$.regularSeasonEndDate' as date) as regular_season_end_date,
        cast(payload ->> '$.playoffEndDate' as date) as playoff_end_date,
        _loaded_at
    from source

),

keyed as (

    select
        -- The response has the dates but not the season id, which is its two years.
        cast(
            extract(year from regular_season_start_date) * 10000
            + extract(year from playoff_end_date) as integer
        ) as season_id,
        preseason_start_date,
        regular_season_start_date,
        regular_season_end_date,
        playoff_end_date,
        _loaded_at
    from renamed

),

latest as (

    select *
    from keyed
    qualify row_number() over (partition by season_id order by _loaded_at desc) = 1

)

select * from latest
