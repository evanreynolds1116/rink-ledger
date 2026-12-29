with credit_versions as (

    select * from {{ ref('snap_goal_credits') }}

),

games as (

    select * from {{ ref('dim_game') }}

),

compared as (

    select
        dbt_scd_id,
        event_id,
        game_id,
        scoring_team_id,
        dbt_valid_from,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id,
        lag(dbt_scd_id) over versions as previous_scd_id,
        lag(scoring_player_id) over versions as previous_scoring_player_id,
        lag(assist1_player_id) over versions as previous_assist1_player_id,
        lag(assist2_player_id) over versions as previous_assist2_player_id
    from credit_versions
    window versions as (partition by event_id order by dbt_valid_from)

),

flagged as (

    select
        dbt_scd_id,
        event_id,
        game_id,
        scoring_team_id,
        dbt_valid_from,
        scoring_player_id,
        assist1_player_id,
        assist2_player_id,
        previous_scoring_player_id,
        previous_assist1_player_id,
        previous_assist2_player_id,
        scoring_player_id is distinct from previous_scoring_player_id as is_scorer_changed,
        assist1_player_id is distinct from previous_assist1_player_id
        or assist2_player_id is distinct from previous_assist2_player_id as is_assist_changed
    from compared
    -- The first version of a goal is not a change.
    where previous_scd_id is not null

)

select
    flagged.dbt_scd_id as scoring_change_id,
    flagged.event_id,
    flagged.game_id,
    games.game_date,
    games.season_id,
    flagged.scoring_team_id as team_id,
    flagged.dbt_valid_from as detected_at,
    case
        when flagged.is_scorer_changed and flagged.is_assist_changed then 'scorer_and_assists'
        when flagged.is_scorer_changed then 'scorer'
        else 'assists'
    end as change_type,
    flagged.previous_scoring_player_id,
    flagged.scoring_player_id as new_scoring_player_id,
    flagged.previous_assist1_player_id,
    flagged.assist1_player_id as new_assist1_player_id,
    flagged.previous_assist2_player_id,
    flagged.assist2_player_id as new_assist2_player_id
from flagged
inner join games on flagged.game_id = games.game_id
where flagged.is_scorer_changed or flagged.is_assist_changed
