-- A table, not a view, so each game's JSON is parsed once per build. As a view, every
-- model and test that reads it parses all of it again and runs out of memory.
{{ config(materialized='table') }}

with source as (

    select * from {{ source('nhl', 'play_by_play') }}

),

latest as (

    select *
    from source
    qualify row_number() over (partition by game_id order by _loaded_at desc) = 1

),

plays as (

    select
        game_id,
        _loaded_at,
        unnest(cast(payload -> '$.plays' as json[])) as play
    from latest

),

renamed as (

    select
        -- eventId is only unique within a game.
        game_id || '-' || (play ->> '$.eventId') as event_id,
        game_id,
        cast(play ->> '$.eventId' as integer) as game_event_id,
        cast(play ->> '$.sortOrder' as integer) as sort_order,
        cast(play ->> '$.typeCode' as integer) as event_type_id,
        play ->> '$.typeDescKey' as event_type,

        -- when
        cast(play ->> '$.periodDescriptor.number' as integer) as period_number,
        play ->> '$.periodDescriptor.periodType' as period_type,
        {{ clock_to_seconds("play ->> '$.timeInPeriod'") }} as period_seconds_elapsed,
        {{ clock_to_seconds("play ->> '$.timeRemaining'") }} as period_seconds_remaining,

        -- game situation
        play ->> '$.situationCode' as situation_code,
        play ->> '$.homeTeamDefendingSide' as home_team_defending_side,
        cast(play ->> '$.details.homeScore' as integer) as home_score,
        cast(play ->> '$.details.awayScore' as integer) as away_score,

        -- where
        cast(play ->> '$.details.eventOwnerTeamId' as integer) as event_owner_team_id,
        cast(play ->> '$.details.xCoord' as integer) as x_coord,
        cast(play ->> '$.details.yCoord' as integer) as y_coord,
        play ->> '$.details.zoneCode' as zone_code,

        -- shots and goals
        play ->> '$.details.shotType' as shot_type,
        cast(play ->> '$.details.shootingPlayerId' as integer) as shooting_player_id,
        cast(play ->> '$.details.blockingPlayerId' as integer) as blocking_player_id,
        cast(play ->> '$.details.goalieInNetId' as integer) as goalie_in_net_id,
        cast(play ->> '$.details.scoringPlayerId' as integer) as scoring_player_id,
        cast(play ->> '$.details.assist1PlayerId' as integer) as assist1_player_id,
        cast(play ->> '$.details.assist2PlayerId' as integer) as assist2_player_id,

        -- other events
        cast(play ->> '$.details.winningPlayerId' as integer) as faceoff_winning_player_id,
        cast(play ->> '$.details.losingPlayerId' as integer) as faceoff_losing_player_id,
        cast(play ->> '$.details.hittingPlayerId' as integer) as hitting_player_id,
        cast(play ->> '$.details.hitteePlayerId' as integer) as hittee_player_id,
        cast(play ->> '$.details.playerId' as integer) as puck_player_id,
        cast(play ->> '$.details.committedByPlayerId' as integer) as penalty_player_id,
        cast(play ->> '$.details.drawnByPlayerId' as integer) as penalty_drawn_by_player_id,
        cast(play ->> '$.details.servedByPlayerId' as integer) as penalty_served_by_player_id,
        play ->> '$.details.typeCode' as penalty_type_code,
        play ->> '$.details.descKey' as penalty_description,
        cast(play ->> '$.details.duration' as integer) as penalty_minutes,
        play ->> '$.details.reason' as reason,
        play ->> '$.details.secondaryReason' as secondary_reason,

        _loaded_at
    from plays

)

select * from renamed
