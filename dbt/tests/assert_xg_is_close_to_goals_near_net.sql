-- The same check as assert_xg_is_close_to_goals, for shots from within 6 feet. The first
-- model was right over a season but far too low here (ADR 0022).
with shots as (

    select * from {{ ref('int_shots__xg') }}

),

features as (

    select * from {{ ref('int_shots__features') }}

),

games as (

    select * from {{ ref('dim_game') }}

)

select
    games.season_id,
    count(*) as shots,
    sum(cast(shots.is_goal as integer)) as goals,
    sum(shots.xg) as xg
from shots
inner join features on shots.event_id = features.event_id
inner join games on shots.game_id = games.game_id
where shots.is_xg_eligible and features.distance_feet < 6
group by 1
having
    count(*) >= 1000
    and abs(sum(cast(shots.is_goal as integer)) / sum(shots.xg) - 1) > 0.2
