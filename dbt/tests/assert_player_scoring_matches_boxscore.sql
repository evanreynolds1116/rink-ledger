-- Goals, assists and shots counted from events must equal the boxscore for every
-- skater. The boxscore leaves these blank for goalies (ADR 0011).
with player_games as (

    select * from {{ ref('fct_player_game') }}

),

boxscores as (

    select * from {{ ref('stg_nhl__player_games') }}

)

select
    player_games.player_game_id,
    player_games.goals,
    boxscores.goals as boxscore_goals,
    player_games.primary_assists + player_games.secondary_assists as assists,
    boxscores.assists as boxscore_assists,
    player_games.shots_on_goal,
    boxscores.shots_on_goal as boxscore_shots_on_goal
from player_games
inner join boxscores on player_games.player_game_id = boxscores.player_game_id
where
    not player_games.is_goalie
    and (
        player_games.goals != boxscores.goals
        or player_games.primary_assists + player_games.secondary_assists != boxscores.assists
        or player_games.shots_on_goal != boxscores.shots_on_goal
    )
