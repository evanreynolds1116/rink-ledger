-- The same counts as fct_team_game, with 5v5 as a row instead of a second set of
-- columns, so metrics can filter on it (ADR 0017).
with team_games as (

    select * from {{ ref('fct_team_game') }}

),

at_5v5 as (

    select
        team_game_id,
        game_id,
        game_date,
        season_id,
        game_type_id,
        team_id,
        true as is_5v5,
        shot_attempts_for_5v5 as shot_attempts_for,
        shot_attempts_against_5v5 as shot_attempts_against,
        unblocked_attempts_for_5v5 as unblocked_attempts_for,
        unblocked_attempts_against_5v5 as unblocked_attempts_against,
        shots_on_goal_for_5v5 as shots_on_goal_for,
        shots_on_goal_against_5v5 as shots_on_goal_against,
        goals_for_5v5 as goals_for,
        goals_against_5v5 as goals_against,
        xg_for_5v5 as xg_for,
        xg_against_5v5 as xg_against
    from team_games

),

at_other_strengths as (

    select
        team_game_id,
        game_id,
        game_date,
        season_id,
        game_type_id,
        team_id,
        false as is_5v5,
        shot_attempts_for - shot_attempts_for_5v5 as shot_attempts_for,
        shot_attempts_against - shot_attempts_against_5v5 as shot_attempts_against,
        unblocked_attempts_for - unblocked_attempts_for_5v5 as unblocked_attempts_for,
        unblocked_attempts_against - unblocked_attempts_against_5v5 as unblocked_attempts_against,
        shots_on_goal_for - shots_on_goal_for_5v5 as shots_on_goal_for,
        shots_on_goal_against - shots_on_goal_against_5v5 as shots_on_goal_against,
        goals_for - goals_for_5v5 as goals_for,
        goals_against - goals_against_5v5 as goals_against,
        xg_for - xg_for_5v5 as xg_for,
        xg_against - xg_against_5v5 as xg_against
    from team_games

),

both_splits as (

    select * from at_5v5
    union all
    select * from at_other_strengths

)

select
    team_game_id || case when is_5v5 then '-5v5' else '-other' end as team_game_strength_id,
    team_game_id,
    game_id,
    game_date,
    season_id,
    game_type_id,
    team_id,
    is_5v5,
    shot_attempts_for,
    shot_attempts_against,
    unblocked_attempts_for,
    unblocked_attempts_against,
    shots_on_goal_for,
    shots_on_goal_against,
    goals_for,
    goals_against,
    xg_for,
    xg_against
from both_splits
