# ADR 0018: The dashboard tool

- **Date:** 2026-12-30
- **Status:** Accepted by the project owner on 2026-12-30. Replaces Evidence, the plan's
  choice.

## Context

The plan picked Evidence because it builds a free static site from SQL and Markdown. That
version is now the legacy one: its packages were last released in February 2026, and the
project's template marks them deprecated. The current version has no static build. It
needs an Evidence account or a server, with a live database connection.

The plan also says that every number on the dashboard must trace to a defined metric.

## Options

| Option | For | Against |
| --- | --- | --- |
| Legacy Evidence | Closest to the plan, free on GitHub Pages, always on | Deprecated |
| Current Evidence | Supported, reads MotherDuck live | Needs an account or a server. Pages would query tables, not metrics |
| **Streamlit** | Maintained, Python like the loader, free public hosting | Free apps sleep after 12 hours without a visit |

## Decisions

1. **Streamlit**, hosted free on Streamlit Community Cloud when it goes public.
2. **The app reads saved metric results, not the warehouse.** `dashboard/export.py` runs
   MetricFlow queries and saves the results as small Parquet files. It joins and renames
   them, and never calculates a metric itself.
3. **The files are committed.** They are about 270 KB in total, the public app needs no
   database token, and CI can open every page.
4. **Regular season only**, so that seasons compare fairly.

## Update, 2026-12-30: team colors, not logos

The NHL's data links to team logos and player photos, but its
[terms](https://www.nhl.com/info/terms-of-service) ask for written consent to reproduce the
logos and limit its other content to personal use. This site is public, so it shows
neither. Badges and nameplates are drawn from team colors, abbreviations and sweater
numbers instead (`dashboard/teams.py`). The number is the one the skater wore most for the
team they played most for that season.

## Consequences

- The dashboard is as fresh as the last export. The nightly run makes one each morning
  (ADR 0020).
- A new number on a page needs a metric first. Rosters are player details, not numbers
  (ADR 0023).
- The shot map needed rink squares, `shot__rink_x` and `shot__rink_y`, and the metric
  `goal_rate`. The team page needed `team_games`, to leave out months of under 4 games.
