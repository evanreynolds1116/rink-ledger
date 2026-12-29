{{ config(materialized='table') }}

with source as (

    select * from {{ source('nhl', 'shift_reports') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by report_key order by _loaded_at desc) = 1

),

report_rows as (

    select
        report_key,
        _loaded_at,
        unnest(json_extract(payload, '$.shifts[*]')) as shift
    from latest

),

renamed as (

    select
        report_key
        || '-' || (shift ->> '$.sweaterNumber')
        || '-' || (shift ->> '$.shiftNumber') as report_shift_id,
        cast(split_part(report_key, '-', 1) as bigint) as game_id,
        split_part(report_key, '-', 2) = 'home' as is_home,
        cast(shift ->> '$.sweaterNumber' as integer) as sweater_number,
        shift ->> '$.playerName' as player_name,
        cast(shift ->> '$.shiftNumber' as integer) as shift_number,
        -- The first overtime is OT. Later ones, in the playoffs, are 5 and up.
        case shift ->> '$.period' when 'OT' then 4 else cast(shift ->> '$.period' as integer) end
            as period_number,
        {{ clock_to_seconds("shift ->> '$.startTime'") }} as start_seconds,
        {{ clock_to_seconds("shift ->> '$.endTime'") }} as end_seconds,
        _loaded_at
    from report_rows

)

select * from renamed
