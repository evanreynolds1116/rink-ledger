-- Points must follow from the record: two for a win, one for an overtime loss.
with standings as (

    select * from {{ ref('stg_nhl__standings') }}

)

select
    standings_team_id,
    points,
    wins,
    overtime_losses
from standings
where
    points != 2 * wins + overtime_losses
    or games_played != wins + losses + overtime_losses
