with sightings as (

    select * from {{ ref('int_player_teams__observed') }}

),

players as (

    select * from {{ ref('stg_nhl__players') }}

),

player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

rosters as (

    select * from {{ ref('stg_nhl__rosters') }}

),

compared as (

    select
        player_id,
        observed_on,
        team_id,
        seen_in,
        lag(team_id) over (partition by player_id order by observed_on) as previous_team_id
    from sightings

),

team_changes as (

    select
        player_id,
        team_id,
        seen_in,
        observed_on as valid_from,
        lead(observed_on) over (partition by player_id order by observed_on) as valid_to
    from compared
    where previous_team_id is null or team_id != previous_team_id

),

-- A new player's bio can be missing for a day, so fall back to what we have.
last_games as (

    select
        player_id,
        player_name,
        position_code
    from player_games
    qualify row_number() over (partition by player_id order by game_id desc) = 1

),

last_rosters as (

    select
        player_id,
        first_name || ' ' || last_name as player_name,
        position_code
    from rosters
    qualify row_number() over (partition by player_id order by _loaded_at desc, season_id desc) = 1

),

current_season as (

    select max(season_id) as season_id
    from rosters

),

-- Mid-trade, a player can be on two rosters. The one that changed last is right.
current_rosters as (

    select
        rosters.player_id,
        rosters.team_abbrev,
        rosters.sweater_number
    from rosters
    inner join current_season on rosters.season_id = current_season.season_id
    qualify
        row_number() over (
            partition by rosters.player_id
            order by rosters._loaded_at desc, rosters.team_abbrev asc
        ) = 1

)

select
    team_changes.player_id || '-' || strftime(team_changes.valid_from, '%Y-%m-%d') as player_key,
    team_changes.player_id,
    coalesce(
        players.first_name || ' ' || players.last_name,
        last_rosters.player_name,
        last_games.player_name
    ) as player_name,
    coalesce(
        players.position_code, last_rosters.position_code, last_games.position_code
    ) as position_code,
    players.shoots_catches,
    players.birth_date,
    players.birth_country,
    players.height_inches,
    players.weight_pounds,
    players.draft_year,
    players.draft_overall_pick,
    current_rosters.team_abbrev as roster_team_abbrev,
    current_rosters.sweater_number as roster_sweater_number,
    team_changes.team_id,
    team_changes.valid_from,
    team_changes.valid_to,
    team_changes.valid_to is null as is_current,
    team_changes.seen_in as valid_from_source
from team_changes
left join players on team_changes.player_id = players.player_id
left join last_rosters on team_changes.player_id = last_rosters.player_id
left join last_games on team_changes.player_id = last_games.player_id
left join current_rosters on team_changes.player_id = current_rosters.player_id
