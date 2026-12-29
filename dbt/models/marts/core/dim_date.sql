with dates as (

    {{ generate_dim_date(var('dim_date_start'), var('dim_date_end')) }}

),

seasons as (

    select * from {{ ref('stg_nhl__seasons') }}

),

-- A season runs from July to June.
dates_with_season as (

    select
        date_day,
        calendar_year,
        month_number,
        month_name,
        day_of_week_number,
        day_name,
        is_weekend,
        case
            when month_number >= 7 then calendar_year * 10000 + calendar_year + 1
            else (calendar_year - 1) * 10000 + calendar_year
        end as season_id
    from dates

)

select
    dates_with_season.date_day,
    dates_with_season.calendar_year,
    dates_with_season.month_number,
    dates_with_season.month_name,
    dates_with_season.day_of_week_number,
    dates_with_season.day_name,
    dates_with_season.is_weekend,
    dates_with_season.season_id,
    case
        when seasons.season_id is null then null
        when dates_with_season.date_day < seasons.preseason_start_date then 'offseason'
        when dates_with_season.date_day < seasons.regular_season_start_date then 'preseason'
        when dates_with_season.date_day <= seasons.regular_season_end_date then 'regular_season'
        when dates_with_season.date_day <= seasons.playoff_end_date then 'playoffs'
        else 'offseason'
    end as season_phase,
    case
        when
            dates_with_season.date_day
            between seasons.regular_season_start_date and seasons.playoff_end_date
            then (dates_with_season.date_day - seasons.regular_season_start_date) // 7 + 1
    end as season_week
from dates_with_season
left join seasons on dates_with_season.season_id = seasons.season_id
