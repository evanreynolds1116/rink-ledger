with games as (

    select * from {{ ref('dim_game') }}

),

attempts as (

    select * from {{ ref('fct_shot_attempts') }}

),

-- The schedule can call a game finished before its events are loaded. Until they are,
-- it would count as a game with no shots (ADR 0011).
loaded_games as (

    select distinct game_id from attempts

),

finished_games as (

    select
        games.game_id,
        games.game_date,
        games.season_id,
        games.game_type_id,
        games.game_type,
        games.home_team_id,
        games.away_team_id,
        games.home_score,
        games.away_score,
        games.went_to_overtime,
        games.went_to_shootout
    from games
    inner join loaded_games on games.game_id = loaded_games.game_id
    where games.is_finished

),

team_games as (

    select
        game_id,
        game_date,
        season_id,
        game_type_id,
        game_type,
        home_team_id as team_id,
        away_team_id as opponent_team_id,
        true as is_home,
        home_score as final_score_for,
        away_score as final_score_against,
        went_to_overtime,
        went_to_shootout
    from finished_games
    union all
    select
        game_id,
        game_date,
        season_id,
        game_type_id,
        game_type,
        away_team_id as team_id,
        home_team_id as opponent_team_id,
        false as is_home,
        away_score as final_score_for,
        home_score as final_score_against,
        went_to_overtime,
        went_to_shootout
    from finished_games

),

results as (

    select
        game_id,
        team_id,
        case
            when final_score_for > final_score_against then 'win'
            -- Only the regular season gives a point for losing in overtime.
            when went_to_overtime and game_type = 'regular_season' then 'overtime_loss'
            else 'loss'
        end as result
    from team_games

),

-- Every attempt in the game, seen from each team. Shootouts are left out here, and
-- penalty shots only count as goals and shots on goal (ADR 0011).
attempts_by_side as (

    select
        team_games.game_id,
        team_games.team_id,
        attempts.team_id = team_games.team_id as is_for,
        attempts.team_id != team_games.team_id as is_against,
        attempts.strength_category != 'penalty_shot' as is_attempt,
        attempts.strength_category != 'penalty_shot' and attempts.is_unblocked_attempt
            as is_unblocked_attempt,
        attempts.is_official_shot_on_goal,
        attempts.is_goal,
        attempts.xg,
        attempts.strength_state = '5v5' as is_5v5,
        attempts.strength_category = 'power_play' as is_power_play
    from team_games
    left join attempts
        on team_games.game_id = attempts.game_id and attempts.strength_category != 'shootout'

),

shooting as (

    select
        game_id,
        team_id,
        count(*) filter (where is_for and is_attempt) as shot_attempts_for,
        count(*) filter (where is_against and is_attempt) as shot_attempts_against,
        count(*) filter (where is_for and is_unblocked_attempt) as unblocked_attempts_for,
        count(*) filter (where is_against and is_unblocked_attempt) as unblocked_attempts_against,
        count(*) filter (where is_for and is_official_shot_on_goal) as shots_on_goal_for,
        count(*) filter (where is_against and is_official_shot_on_goal) as shots_on_goal_against,
        count(*) filter (where is_for and is_goal) as goals_for,
        count(*) filter (where is_against and is_goal) as goals_against,
        coalesce(sum(xg) filter (where is_for), 0) as xg_for,
        coalesce(sum(xg) filter (where is_against), 0) as xg_against,
        count(*) filter (where is_for and is_goal and xg is not null) as goals_with_xg_for,
        count(*) filter (where is_against and is_goal and xg is not null)
            as goals_with_xg_against,
        count(*) filter (where is_for and is_5v5) as shot_attempts_for_5v5,
        count(*) filter (where is_against and is_5v5) as shot_attempts_against_5v5,
        count(*) filter (where is_for and is_unblocked_attempt and is_5v5)
            as unblocked_attempts_for_5v5,
        count(*) filter (where is_against and is_unblocked_attempt and is_5v5)
            as unblocked_attempts_against_5v5,
        count(*) filter (where is_for and is_official_shot_on_goal and is_5v5)
            as shots_on_goal_for_5v5,
        count(*) filter (where is_against and is_official_shot_on_goal and is_5v5)
            as shots_on_goal_against_5v5,
        count(*) filter (where is_for and is_goal and is_5v5) as goals_for_5v5,
        count(*) filter (where is_against and is_goal and is_5v5) as goals_against_5v5,
        coalesce(sum(xg) filter (where is_for and is_5v5), 0) as xg_for_5v5,
        coalesce(sum(xg) filter (where is_against and is_5v5), 0) as xg_against_5v5,
        count(*) filter (where is_for and is_goal and is_power_play) as power_play_goals_for,
        count(*) filter (where is_against and is_goal and is_power_play)
            as power_play_goals_against
    from attempts_by_side
    group by 1, 2

)

select
    -- keys
    team_games.game_id || '-' || team_games.team_id as team_game_id,
    team_games.game_id,
    team_games.game_date,
    team_games.season_id,
    team_games.game_type_id,
    team_games.team_id,
    team_games.opponent_team_id,
    team_games.is_home,

    -- result
    results.result,
    team_games.went_to_overtime,
    team_games.went_to_shootout,
    -- Playoff games give no standings points.
    case
        when team_games.game_type != 'regular_season' then null
        when results.result = 'win' then 2
        when results.result = 'overtime_loss' then 1
        else 0
    end as standings_points,
    team_games.final_score_for,
    team_games.final_score_against,

    -- goals and shots, without shootouts (ADR 0011)
    shooting.shot_attempts_for,
    shooting.shot_attempts_against,
    shooting.unblocked_attempts_for,
    shooting.unblocked_attempts_against,
    shooting.shots_on_goal_for,
    shooting.shots_on_goal_against,
    shooting.goals_for,
    shooting.goals_against,
    shooting.xg_for,
    shooting.xg_against,
    shooting.goals_with_xg_for,
    shooting.goals_with_xg_against,
    shooting.shot_attempts_for_5v5,
    shooting.shot_attempts_against_5v5,
    shooting.unblocked_attempts_for_5v5,
    shooting.unblocked_attempts_against_5v5,
    shooting.shots_on_goal_for_5v5,
    shooting.shots_on_goal_against_5v5,
    shooting.goals_for_5v5,
    shooting.goals_against_5v5,
    shooting.xg_for_5v5,
    shooting.xg_against_5v5,
    shooting.power_play_goals_for,
    shooting.power_play_goals_against
from team_games
inner join results
    on team_games.game_id = results.game_id and team_games.team_id = results.team_id
inner join shooting
    on team_games.game_id = shooting.game_id and team_games.team_id = shooting.team_id
