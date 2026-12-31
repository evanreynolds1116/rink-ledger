-- Every player on a current roster must have that team in dim_player, and nobody else may
-- have a roster team. Mid-trade a player can be on two rosters; either will do here.
with rosters as (

    select * from {{ ref('stg_nhl__rosters') }}

),

players as (

    select * from {{ ref('dim_player') }}

),

current_rosters as (

    select
        player_id,
        team_abbrev
    from rosters
    qualify season_id = max(season_id) over ()

),

listed as (

    select distinct
        player_id,
        roster_team_abbrev
    from players
    where roster_team_abbrev is not null

),

missing as (

    select current_rosters.player_id
    from current_rosters
    left join listed on current_rosters.player_id = listed.player_id
    where listed.player_id is null

),

wrong as (

    select listed.player_id
    from listed
    left join current_rosters
        on
            listed.player_id = current_rosters.player_id
            and listed.roster_team_abbrev = current_rosters.team_abbrev
    where current_rosters.player_id is null

)

select
    player_id,
    'missing' as problem
from missing
union all
select
    player_id,
    'wrong team' as problem
from wrong
