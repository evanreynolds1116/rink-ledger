{# One row per calendar date from start_date to end_date, both included. #}
{% macro generate_dim_date(start_date, end_date) %}
    with spine as (

        {{ dbt_utils.date_spine(
            datepart="day",
            start_date="cast('" ~ start_date ~ "' as date)",
            end_date="(cast('" ~ end_date ~ "' as date) + interval 1 day)"
        ) }}

    )

    select
        cast(date_day as date) as date_day,
        cast(extract(year from date_day) as integer) as calendar_year,
        cast(extract(month from date_day) as integer) as month_number,
        monthname(date_day) as month_name,
        cast(extract(isodow from date_day) as integer) as day_of_week_number,
        dayname(date_day) as day_name,
        extract(isodow from date_day) >= 6 as is_weekend
    from spine
{% endmacro %}
