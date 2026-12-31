# ADR 0024: Checking shot attempts against an outside count

- **Date:** 2026-12-31
- **Status:** Accepted by the project owner on 2026-12-31. Follows up on ADR 0006, whose
  definition had not been checked.

## Context

Goals and shots on goal are checked against the league's boxscore, but it has no
missed shots, so shot attempts (Corsi) had no outside check. The league publishes
totals, but its stats API still refuses our queries (HTTP 403 on 2026-12-31).

## Options

| Option | For | Against |
| --- | --- | --- |
| The league's stats API | Official | Refuses the queries. We do not work around that |
| MoneyPuck's shot files | One row per shot | Leave out blocked shots |
| **MoneyPuck's team game file** | Counts blocked shots, by game and strength | Probably built from the same play-by-play |

## Decisions

1. **Compare with MoneyPuck's team game file,** using `ingest/scripts/compare_moneypuck.py`.
   It is run by hand, so neither CI nor the nightly run depends on another site.
2. **Do not commit the file.** It is free for non-commercial use with credit, but its page
   does not say whether it may be shared again.
3. **Keep the definition in ADR 0006.** Shots blocked by a teammate count, and penalty shots
   do not count as attempts (ADR 0011).

## Result

Data: [MoneyPuck.com](https://moneypuck.com/data.htm), downloaded 2026-12-31.

**Regular-season totals,** all 32 teams, 2026-27 through December 30:

| Season | Our attempts | MoneyPuck's | Difference | Largest for one team |
| --- | --- | --- | --- | --- |
| 2023-24 | 159,470 | 159,519 | -49 | 5 |
| 2024-25 | 156,084 | 156,116 | -32 | 4 |
| 2025-26 | 152,924 | 152,961 | -37 | 3 |
| 2026-27 | 72,614 | 72,630 | -16 | 2 |

That is 134 of about 541,000, or 0.025%. Goals are equal for every team in every season.

**Game by game,** for 494 team-games: every 2023-24 Flyers, 2024-25 Canadiens and 2025-26
Avalanche game, plus the CI sample game. The three teams were picked because their totals
differed in different ways, so this sample should differ more than most.

| Count | Equal | Why the rest differ |
| --- | --- | --- |
| Attempts | 479 | 14 have one penalty shot, which MoneyPuck counts. 1 is a single shot (below) |
| Attempts at 5v5 | 477 | The same 15: MoneyPuck puts penalty shots under 5v5. 2 more are unexplained, by one attempt each |
| Shots on goal | 488 | 4 have a goal with no shot type, which the boxscore does not count as a shot (ADR 0006). 2 are single shots (below) |
| Goals | 494 | |

- **Shots blocked by a teammate:** these games have 742, and blocked shots are equal in 493 of
  494 team-games. MoneyPuck counts them too.
- **Two games differ by a single shot:** 2024021301 (Montréal) and 2025021298 (Colorado). The
  boxscore agrees with our shots on goal in both: 22 and 38, against 21 and 39.

## Consequences

- Our CF% can be compared with MoneyPuck's. Penalty shots are the only rule that differs, and
  they are about one attempt in 2,000 here.
- **This checks our counting, not the league's recording.** Both counts probably start from the
  same play-by-play, so a shot the scorer missed is missing from both.
- The game-by-game reasons are shown for these 494 team-games only. For other games they are
  likely, not checked. `--games` compares every game in a full warehouse.
