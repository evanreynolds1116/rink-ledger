{% docs __overview__ %}

# Rink Ledger

NHL play-by-play data as a tested star schema, built with dbt and DuckDB. The code and
the reasons behind each design choice are on
[GitHub](https://github.com/evanreynolds1116/rink-ledger).

## Where to start

- **`fct_shot_attempts`**: every shot attempt, with strength, score state, location and
  how far it got (blocked, missed, saved, goal).
- **`fct_events`**: every play-by-play event.
- **Metrics**: CF%, xGF%, PDO and the rest, each defined once.
- **`dim_game`, `dim_team`, `dim_date`, `dim_event_type`**: what to join them to.

To see how a model is built, open it and click the blue graph button at the bottom right.

## Layers

| Layer | Schema | What it does |
| --- | --- | --- |
| Staging | `staging` | Renames, casts and keeps the latest version of each game |
| Intermediate | `intermediate` | Works out strength, score, clock and rink direction |
| Marts | `core`, `hockey` | Facts and dimensions, and player and team games |

Every model's description gives its grain. This site is built from one sample game, so
any table sizes shown are not the real ones.

{% enddocs %}
