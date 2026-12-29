-- A table, not a view, so each game's JSON is parsed once per build.
{{ config(materialized='table') }}

with source as (

    select * from {{ source('nhl', 'shifts') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by game_id order by _loaded_at desc) = 1

),

-- Shift charts are the largest payload. Reading the needed fields straight into typed
-- columns, not through JSON for each row, cuts the memory for four seasons from more
-- than 6 GB to 4 GB.
chart_rows as (

    select
        game_id,
        _loaded_at,
        unnest(
            json_transform(
                payload,
                '{
                    "data": [{
                        "id": "BIGINT",
                        "typeCode": "INTEGER",
                        "playerId": "INTEGER",
                        "teamId": "INTEGER",
                        "shiftNumber": "INTEGER",
                        "period": "INTEGER",
                        "startTime": "VARCHAR",
                        "endTime": "VARCHAR",
                        "duration": "VARCHAR"
                    }]
                }'
            ).data
        ) as chart_row
    from latest

),

renamed as (

    select
        chart_rows.chart_row.id as shift_id,
        chart_rows.game_id,
        chart_rows.chart_row.playerid as player_id,
        chart_rows.chart_row.teamid as team_id,
        chart_rows.chart_row.shiftnumber as shift_number,
        chart_rows.chart_row.period as period_number,
        {{ clock_to_seconds("chart_rows.chart_row.starttime") }} as start_seconds,
        {{ clock_to_seconds("chart_rows.chart_row.endtime") }} as end_seconds,
        {{ clock_to_seconds("chart_rows.chart_row.duration") }} as duration_seconds,
        chart_rows._loaded_at
    from chart_rows
    -- 517 is a shift. The chart also has goal markers, 505 (ADR 0001).
    where chart_rows.chart_row.typecode = 517

)

select * from renamed
