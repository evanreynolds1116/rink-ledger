with source as (

    select * from {{ source('nhl', 'players') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by player_id order by _loaded_at desc) = 1

),

renamed as (

    select
        player_id,
        payload ->> '$.firstName.default' as first_name,
        payload ->> '$.lastName.default' as last_name,
        payload ->> '$.position' as position_code,
        payload ->> '$.shootsCatches' as shoots_catches,
        cast(payload ->> '$.birthDate' as date) as birth_date,
        payload ->> '$.birthCity.default' as birth_city,
        payload ->> '$.birthStateProvince.default' as birth_state_province,
        payload ->> '$.birthCountry' as birth_country,
        cast(payload ->> '$.heightInInches' as integer) as height_inches,
        cast(payload ->> '$.weightInPounds' as integer) as weight_pounds,
        cast(payload ->> '$.draftDetails.year' as integer) as draft_year,
        cast(payload ->> '$.draftDetails.round' as integer) as draft_round,
        cast(payload ->> '$.draftDetails.overallPick' as integer) as draft_overall_pick,
        _loaded_at
    from latest

)

select * from renamed
