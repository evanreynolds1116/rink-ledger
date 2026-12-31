-- The same counts as fct_player_game, with 5v5 as a row instead of a second set of
-- columns, so metrics can filter on it (ADR 0017).
-- Only skaters in games with shift data, because nobody else has on-ice counts.
-- toi_seconds and points are the skater's own. The rest counts everyone's shots.
with player_games as (

    select * from {{ ref('fct_player_game') }}

),

at_5v5 as (

    select
        player_game_id,
        game_id,
        game_date,
        season_id,
        game_type_id,
        player_id,
        team_id,
        true as is_5v5,
        toi_seconds_5v5 as toi_seconds,
        points_5v5 as points,
        on_ice_shot_attempts_for_5v5 as shot_attempts_for,
        on_ice_shot_attempts_against_5v5 as shot_attempts_against,
        on_ice_unblocked_attempts_for_5v5 as unblocked_attempts_for,
        on_ice_unblocked_attempts_against_5v5 as unblocked_attempts_against,
        on_ice_shots_on_goal_for_5v5 as shots_on_goal_for,
        on_ice_shots_on_goal_against_5v5 as shots_on_goal_against,
        on_ice_goals_for_5v5 as goals_for,
        on_ice_goals_against_5v5 as goals_against,
        on_ice_xg_for_5v5 as xg_for,
        on_ice_xg_against_5v5 as xg_against
    from player_games
    where has_shift_data and not is_goalie

),

at_other_strengths as (

    select
        player_game_id,
        game_id,
        game_date,
        season_id,
        game_type_id,
        player_id,
        team_id,
        false as is_5v5,
        toi_seconds - toi_seconds_5v5 as toi_seconds,
        points - points_5v5 as points,
        on_ice_shot_attempts_for - on_ice_shot_attempts_for_5v5 as shot_attempts_for,
        on_ice_shot_attempts_against - on_ice_shot_attempts_against_5v5 as shot_attempts_against,
        on_ice_unblocked_attempts_for - on_ice_unblocked_attempts_for_5v5 as unblocked_attempts_for,
        on_ice_unblocked_attempts_against - on_ice_unblocked_attempts_against_5v5
            as unblocked_attempts_against,
        on_ice_shots_on_goal_for - on_ice_shots_on_goal_for_5v5 as shots_on_goal_for,
        on_ice_shots_on_goal_against - on_ice_shots_on_goal_against_5v5 as shots_on_goal_against,
        on_ice_goals_for - on_ice_goals_for_5v5 as goals_for,
        on_ice_goals_against - on_ice_goals_against_5v5 as goals_against,
        on_ice_xg_for - on_ice_xg_for_5v5 as xg_for,
        on_ice_xg_against - on_ice_xg_against_5v5 as xg_against
    from player_games
    where has_shift_data and not is_goalie

),

both_splits as (

    select * from at_5v5
    union all
    select * from at_other_strengths

)

select
    player_game_id || case when is_5v5 then '-5v5' else '-other' end as player_game_strength_id,
    player_game_id,
    game_id,
    game_date,
    season_id,
    game_type_id,
    player_id,
    team_id,
    is_5v5,
    toi_seconds,
    points,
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
