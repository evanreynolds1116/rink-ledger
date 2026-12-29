-- Plus/minus worked out from who was on the ice for each goal must equal the
-- league's own. It leaves out goals by the team with more players, counting goalies,
-- and penalty shots. One goal credited to the wrong line can put 12 skaters off, so a
-- game fails only if more than that are (ADR 0009).
with player_games as (

    select * from {{ ref('fct_player_game') }}

),

events as (

    select * from {{ ref('int_events__enriched') }}

),

on_ice as (

    select * from {{ ref('int_events__players_on_ice') }}

),

goals as (

    select
        event_id,
        is_home_event,
        home_skaters + cast(is_home_goalie_in_net as integer) as home_players,
        away_skaters + cast(is_away_goalie_in_net as integer) as away_players
    from events
    where event_type = 'goal' and strength_category not in ('shootout', 'penalty_shot')

),

counted_goals as (

    select event_id
    from goals
    where
        (is_home_event and home_players <= away_players)
        or (not is_home_event and away_players <= home_players)

),

on_ice_plus_minus as (

    select
        on_ice.game_id,
        on_ice.player_id,
        sum(case when on_ice.is_event_team then 1 else -1 end) as plus_minus
    from on_ice
    inner join counted_goals on on_ice.event_id = counted_goals.event_id
    group by 1, 2

)

select
    player_games.game_id,
    count(*) as skaters_off
from player_games
left join on_ice_plus_minus
    on
        player_games.game_id = on_ice_plus_minus.game_id
        and player_games.player_id = on_ice_plus_minus.player_id
where
    not player_games.is_goalie
    and player_games.has_shift_data
    and player_games.plus_minus != coalesce(on_ice_plus_minus.plus_minus, 0)
group by 1
having count(*) > 12
