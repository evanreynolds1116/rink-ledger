with player_games as (

    select * from {{ ref('stg_nhl__player_games') }}

),

games as (

    select * from {{ ref('dim_game') }}

),

players as (

    select * from {{ ref('dim_player') }}

),

attempts as (

    select * from {{ ref('fct_shot_attempts') }}

),

goal_credits as (

    select * from {{ ref('stg_nhl__goal_credits') }}

),

on_ice as (

    select * from {{ ref('int_events__players_on_ice') }}

),

ice_time as (

    select * from {{ ref('int_ice_time__split') }}

),

charted_games as (

    select distinct game_id from {{ ref('int_shifts__cleaned') }}

),

ice_time_5v5 as (

    select
        game_id,
        player_id,
        sum(toi_seconds) as toi_seconds
    from ice_time
    where strength_state = '5v5'
    group by 1, 2

),

goals as (

    select
        goal_credits.game_id,
        goal_credits.period_type,
        goal_credits.scoring_player_id,
        goal_credits.assist1_player_id,
        goal_credits.assist2_player_id,
        coalesce(attempts.strength_state = '5v5', false) as is_5v5
    from goal_credits
    left join attempts on goal_credits.event_id = attempts.event_id

),

-- One row per player credited on a goal. Shootout goals credit nobody.
credits as (

    select
        game_id,
        is_5v5,
        scoring_player_id as player_id,
        'goal' as credit
    from goals
    where period_type != 'SO'
    union all
    select
        game_id,
        is_5v5,
        assist1_player_id as player_id,
        'primary_assist' as credit
    from goals
    where period_type != 'SO' and assist1_player_id is not null
    union all
    select
        game_id,
        is_5v5,
        assist2_player_id as player_id,
        'secondary_assist' as credit
    from goals
    where period_type != 'SO' and assist2_player_id is not null

),

scoring as (

    select
        game_id,
        player_id,
        count(*) filter (where credit = 'goal') as goals,
        count(*) filter (where credit = 'primary_assist') as primary_assists,
        count(*) filter (where credit = 'secondary_assist') as secondary_assists,
        count(*) filter (where is_5v5) as points_5v5
    from credits
    group by 1, 2

),

shooting as (

    select
        game_id,
        shooter_player_id as player_id,
        count(*) filter (where strength_category != 'penalty_shot') as shot_attempts,
        count(*) filter (where is_official_shot_on_goal) as shots_on_goal,
        sum(xg) as xg,
        count(*) filter (where is_goal and xg is not null) as goals_with_xg
    from attempts
    where strength_category != 'shootout'
    group by 1, 2

),

on_ice_attempts as (

    select
        on_ice.game_id,
        on_ice.player_id,
        on_ice.is_event_team as is_for,
        not on_ice.is_event_team as is_against,
        attempts.is_unblocked_attempt,
        attempts.is_official_shot_on_goal,
        attempts.is_goal,
        attempts.xg,
        attempts.strength_state = '5v5' as is_5v5
    from on_ice
    inner join attempts on on_ice.event_id = attempts.event_id
    where attempts.strength_category not in ('shootout', 'penalty_shot')

),

-- Starts from the skaters, so one who was on for no attempts gets 0. Goalies and games
-- without a shift chart have no row, so their counts are null (ADR 0011).
skater_attempts as (

    select
        player_games.game_id,
        player_games.player_id,
        on_ice_attempts.is_for,
        on_ice_attempts.is_against,
        on_ice_attempts.is_unblocked_attempt,
        on_ice_attempts.is_official_shot_on_goal,
        on_ice_attempts.is_goal,
        on_ice_attempts.xg,
        on_ice_attempts.is_5v5
    from player_games
    inner join charted_games on player_games.game_id = charted_games.game_id
    left join on_ice_attempts
        on
            player_games.game_id = on_ice_attempts.game_id
            and player_games.player_id = on_ice_attempts.player_id
    where player_games.position_code != 'G'

),

on_ice_totals as (

    select
        game_id,
        player_id,
        count(*) filter (where is_for) as shot_attempts_for,
        count(*) filter (where is_against) as shot_attempts_against,
        count(*) filter (where is_for and is_unblocked_attempt) as unblocked_attempts_for,
        count(*) filter (where is_against and is_unblocked_attempt) as unblocked_attempts_against,
        count(*) filter (where is_for and is_official_shot_on_goal) as shots_on_goal_for,
        count(*) filter (where is_against and is_official_shot_on_goal) as shots_on_goal_against,
        count(*) filter (where is_for and is_goal) as goals_for,
        count(*) filter (where is_against and is_goal) as goals_against,
        coalesce(sum(xg) filter (where is_for), 0) as xg_for,
        coalesce(sum(xg) filter (where is_against), 0) as xg_against,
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
        coalesce(sum(xg) filter (where is_against and is_5v5), 0) as xg_against_5v5
    from skater_attempts
    group by 1, 2

)

select
    -- keys
    player_games.player_game_id,
    player_games.game_id,
    games.game_date,
    games.season_id,
    games.game_type_id,
    player_games.player_id,
    players.player_key,
    player_games.team_id,
    case when player_games.is_home then games.away_team_id else games.home_team_id end
        as opponent_team_id,
    player_games.is_home,
    player_games.position_code,
    player_games.position_code = 'G' as is_goalie,
    player_games.sweater_number,

    -- ice time
    player_games.toi_seconds,
    -- Boxscore and shifts can differ by a few seconds, and 5v5 is never more than the total.
    case
        when charted_games.game_id is not null
            then least(coalesce(ice_time_5v5.toi_seconds, 0), player_games.toi_seconds)
    end as toi_seconds_5v5,
    player_games.shifts,

    -- the player's own numbers
    coalesce(scoring.goals, 0) as goals,
    coalesce(scoring.primary_assists, 0) as primary_assists,
    coalesce(scoring.secondary_assists, 0) as secondary_assists,
    coalesce(scoring.goals + scoring.primary_assists + scoring.secondary_assists, 0) as points,
    coalesce(scoring.points_5v5, 0) as points_5v5,
    coalesce(shooting.shot_attempts, 0) as shot_attempts,
    coalesce(shooting.shots_on_goal, 0) as shots_on_goal,
    coalesce(shooting.xg, 0) as xg,
    coalesce(shooting.goals_with_xg, 0) as goals_with_xg,
    player_games.hits,
    player_games.blocked_shots,
    player_games.penalty_minutes,
    player_games.plus_minus,

    -- goalies
    player_games.shots_against,
    player_games.goals_against,

    -- while on the ice: null for goalies and in games without a shift chart
    charted_games.game_id is not null as has_shift_data,
    on_ice_totals.shot_attempts_for as on_ice_shot_attempts_for,
    on_ice_totals.shot_attempts_against as on_ice_shot_attempts_against,
    on_ice_totals.unblocked_attempts_for as on_ice_unblocked_attempts_for,
    on_ice_totals.unblocked_attempts_against as on_ice_unblocked_attempts_against,
    on_ice_totals.shots_on_goal_for as on_ice_shots_on_goal_for,
    on_ice_totals.shots_on_goal_against as on_ice_shots_on_goal_against,
    on_ice_totals.goals_for as on_ice_goals_for,
    on_ice_totals.goals_against as on_ice_goals_against,
    on_ice_totals.xg_for as on_ice_xg_for,
    on_ice_totals.xg_against as on_ice_xg_against,
    on_ice_totals.shot_attempts_for_5v5 as on_ice_shot_attempts_for_5v5,
    on_ice_totals.shot_attempts_against_5v5 as on_ice_shot_attempts_against_5v5,
    on_ice_totals.unblocked_attempts_for_5v5 as on_ice_unblocked_attempts_for_5v5,
    on_ice_totals.unblocked_attempts_against_5v5 as on_ice_unblocked_attempts_against_5v5,
    on_ice_totals.shots_on_goal_for_5v5 as on_ice_shots_on_goal_for_5v5,
    on_ice_totals.shots_on_goal_against_5v5 as on_ice_shots_on_goal_against_5v5,
    on_ice_totals.goals_for_5v5 as on_ice_goals_for_5v5,
    on_ice_totals.goals_against_5v5 as on_ice_goals_against_5v5,
    on_ice_totals.xg_for_5v5 as on_ice_xg_for_5v5,
    on_ice_totals.xg_against_5v5 as on_ice_xg_against_5v5
from player_games
inner join games on player_games.game_id = games.game_id
left join players
    on
        player_games.player_id = players.player_id
        and games.game_date >= players.valid_from
        and (games.game_date < players.valid_to or players.valid_to is null)
left join charted_games on player_games.game_id = charted_games.game_id
left join ice_time_5v5
    on
        player_games.game_id = ice_time_5v5.game_id
        and player_games.player_id = ice_time_5v5.player_id
left join scoring
    on player_games.game_id = scoring.game_id and player_games.player_id = scoring.player_id
left join shooting
    on player_games.game_id = shooting.game_id and player_games.player_id = shooting.player_id
left join on_ice_totals
    on
        player_games.game_id = on_ice_totals.game_id
        and player_games.player_id = on_ice_totals.player_id
