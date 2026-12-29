with source as (

    select * from {{ source('nhl', 'rosters') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by roster_key order by _loaded_at desc) = 1

),

roster_spots as (

    select
        roster_key,
        _loaded_at,
        -- Forwards, defensemen and goalies are separate lists with the same fields.
        unnest(json_extract(payload, '$.*[*]')) as roster_spot
    from latest

),

renamed as (

    select
        roster_key || '-' || (roster_spot ->> '$.id') as roster_player_id,
        split_part(roster_key, '-', 1) as team_abbrev,
        cast(split_part(roster_key, '-', 2) as integer) as season_id,
        cast(roster_spot ->> '$.id' as integer) as player_id,
        roster_spot ->> '$.firstName.default' as first_name,
        roster_spot ->> '$.lastName.default' as last_name,
        roster_spot ->> '$.positionCode' as position_code,
        cast(roster_spot ->> '$.sweaterNumber' as integer) as sweater_number,
        _loaded_at
    from roster_spots

)

select * from renamed
