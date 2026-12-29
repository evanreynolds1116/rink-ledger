with player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

games as (

    select * from {{ ref('stg_nhl__games') }}

),

roster_changes as (

    select * from {{ ref('snap_player_team') }}

),

-- Utah has used one abbreviation under two team ids, so the season matters.
team_abbrevs as (

    select
        season_id,
        home_team_abbrev as team_abbrev,
        home_team_id as team_id
    from games
    union
    select
        season_id,
        away_team_abbrev as team_abbrev,
        away_team_id as team_id
    from games

),

sightings as (

    select
        player_games.player_id,
        games.game_date as observed_on,
        player_games.team_id,
        'game' as seen_in
    from player_games
    inner join games on player_games.game_id = games.game_id
    union all
    select
        roster_changes.player_id,
        cast(roster_changes.dbt_valid_from as date) as observed_on,
        team_abbrevs.team_id,
        'roster' as seen_in
    from roster_changes
    inner join team_abbrevs
        on
            roster_changes.season_id = team_abbrevs.season_id
            and roster_changes.team_abbrev = team_abbrevs.team_abbrev

)

select
    player_id || '-' || strftime(observed_on, '%Y-%m-%d') as player_date_id,
    player_id,
    observed_on,
    team_id,
    seen_in
from sightings
-- Rosters are pulled in the morning, so a game that day is newer (ADR 0010).
qualify
    row_number() over (
        partition by player_id, observed_on
        order by case seen_in when 'game' then 1 else 2 end, team_id
    ) = 1
