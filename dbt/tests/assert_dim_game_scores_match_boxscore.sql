-- dim_game takes scores from the schedule. They must match the boxscore, which
-- is loaded separately, or the stored schedule is out of date. Boxscores with
-- no finished game in dim_game are returned too.
with games as (

    select * from {{ ref('dim_game') }}

),

boxscores as (

    select * from {{ ref('stg_nhl__boxscores') }}

)

select
    boxscores.game_id,
    games.home_score,
    boxscores.home_score as boxscore_home_score,
    games.away_score,
    boxscores.away_score as boxscore_away_score,
    games.last_period_type,
    boxscores.last_period_type as boxscore_last_period_type
from boxscores
left join games on boxscores.game_id = games.game_id
where
    games.home_score is distinct from boxscores.home_score
    or games.away_score is distinct from boxscores.away_score
    or games.last_period_type is distinct from boxscores.last_period_type
