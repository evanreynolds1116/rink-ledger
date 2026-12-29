-- Official shots on goal counted from fct_shot_attempts must equal the boxscore for
-- each team (ADR 0006).
with attempts as (

    select * from {{ ref('fct_shot_attempts') }}

),

boxscores as (

    select * from {{ ref('stg_nhl__boxscores') }}

),

boxscore_shots as (

    select
        game_id,
        home_team_id as team_id,
        home_shots_on_goal as shots_on_goal
    from boxscores
    union all
    select
        game_id,
        away_team_id as team_id,
        away_shots_on_goal as shots_on_goal
    from boxscores

),

event_shots as (

    select
        game_id,
        team_id,
        count(*) as shots_on_goal
    from attempts
    where is_official_shot_on_goal
    group by 1, 2

)

select
    boxscore_shots.game_id,
    boxscore_shots.team_id,
    boxscore_shots.shots_on_goal as boxscore_shots_on_goal,
    coalesce(event_shots.shots_on_goal, 0) as event_shots_on_goal
from boxscore_shots
left join event_shots
    on
        boxscore_shots.game_id = event_shots.game_id
        and boxscore_shots.team_id = event_shots.team_id
where boxscore_shots.shots_on_goal != coalesce(event_shots.shots_on_goal, 0)
