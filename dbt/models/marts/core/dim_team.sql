with teams as (

    select * from {{ ref('nhl_teams') }}

),

games as (

    select * from {{ ref('stg_nhl__games') }}

),

team_games as (

    select
        home_team_id as team_id,
        season_id
    from games
    union all
    select
        away_team_id as team_id,
        season_id
    from games

),

seasons_played as (

    select
        team_id,
        min(season_id) as first_season_id,
        max(season_id) as last_season_id
    from team_games
    group by 1

)

select
    teams.team_id,
    teams.team_abbrev,
    teams.team_name,
    teams.franchise_id,
    -- The name of the franchise's most recent team, so Utah has one name.
    first_value(teams.team_name) over (
        partition by teams.franchise_id
        order by seasons_played.last_season_id desc nulls last, teams.team_id desc
    ) as franchise_name,
    teams.conference,
    teams.division,
    seasons_played.first_season_id,
    seasons_played.last_season_id
from teams
left join seasons_played on teams.team_id = seasons_played.team_id
