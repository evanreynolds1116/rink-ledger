-- Over a whole season, expected goals must add up to roughly the goals scored from the
-- same shots. A large gap means the coefficients or the inputs are wrong. Skips seasons
-- with too few shots to tell.
with shots as (

    select * from {{ ref('int_shots__xg') }}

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
inner join games on shots.game_id = games.game_id
where shots.is_xg_eligible
group by 1
having
    count(*) >= 20000
    and abs(sum(cast(shots.is_goal as integer)) / sum(shots.xg) - 1) > 0.1
