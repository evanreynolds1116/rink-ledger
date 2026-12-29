# ADR 0001: Source endpoints as they actually are

- **Date:** 2026-12-12
- **Status:** Accepted. Decision 2 (scoring-credit source) accepted by the
  project owner on 2026-12-12: play-by-play goal events (option B).

## Context

The plan lists NHL API endpoints "approximate, from memory". The API is public
but undocumented and has no official support, so before any model depends on
it, each endpoint was called once for a recent final game and the raw response
was saved as a fixture.

- Sample game: **2026020510**, NYR 5 @ DET 4 (OT), 2026-12-11, `gameState = OFF`
- Also captured: DET roster for 20262027, standings and schedule for
  2026-12-11, and one player bio (8478891)
- Fixtures: [`ingest/tests/fixtures/`](../../ingest/tests/fixtures/), with
  URL, status and SHA-256 for each in `manifest.json`
- Re-capture with `ingest/scripts/capture_fixtures.py`
- The findings below are enforced by `ingest/tests/test_fixture_contracts.py`,
  so a refreshed fixture with a different shape fails CI

## Findings

All seven planned endpoints returned HTTP 200 at the URL in the plan, with no
redirects.

| Endpoint | Matches plan? | Notes |
| --- | --- | --- |
| `v1/schedule/{date}` | Yes, but wider | Returns `gameWeek`: **7 days** starting at `{date}`, not one day. |
| `v1/gamecenter/{id}/play-by-play` | Yes | `plays[]` with `eventId` (unique per game), `sortOrder`, `periodDescriptor`, `timeInPeriod`, `situationCode`, `homeTeamDefendingSide`, `typeCode`, `typeDescKey`, `details`. Also `rosterSpots[]`. Its top-level `summary` is `{}`. |
| `v1/gamecenter/{id}/boxscore` | **No scoring summary** | Has `playerByGameStats` (forwards / defense / goalies per team) and `gameOutcome`. No `summary` key. |
| `stats/rest/en/shiftcharts?cayenneExp=gameId={id}` | Yes, with a catch | Different host and envelope: `{data[], total}`. `data` **mixes goal rows into shifts** (see below). |
| `v1/roster/{team}/{season}` | Yes | `forwards[]`, `defensemen[]`, `goalies[]`. |
| `v1/player/{id}/landing` | Yes | `playerId`, `position`, `shootsCatches`, `birthDate`, `currentTeamId`, plus career and season totals. |
| `v1/standings/{date}` | Yes | `standings[]`, one row per team (32), with `conferenceName`, `divisionName`, `seasonId`, `date`. |

Field-level facts the models will depend on:

1. **Play-by-play event types** seen in this game (`typeCode`: `typeDescKey`):
   502 faceoff, 503 hit, 504 giveaway, 505 goal, 506 shot-on-goal, 507
   missed-shot, 508 blocked-shot, 509 penalty, 516 stoppage, 520 period-start,
   521 period-end, 524 game-end, 525 takeaway, 535 delayed-penalty. Others
   (shootout attempts, for example) were not in this game.
2. **Shot events** carry `xCoord`, `yCoord`, `zoneCode`, `shotType`,
   `eventOwnerTeamId`. Blocked shots have `shootingPlayerId` and
   `blockingPlayerId` but no `shotType`.
3. **Goal events carry scoring credit:** `scoringPlayerId`, `assist1PlayerId`,
   `assist2PlayerId`, `goalieInNetId`, plus running `homeScore` / `awayScore`.
   The 9 goal events equal the 5–4 final score (the OT goal is included).
4. **`situationCode`** is a 4-character string on every play. Values seen:
   `1551` (270 plays), `1541`, `1451`, `1560`, `1331`, `0431`. The community
   reading (away goalie, away skaters, home skaters, home goalie) fits these
   values but is **not verified here**. The strength-state ADR in Phase 1 has to
   confirm it against penalties and empty-net goals before the
   `strength_state` macro relies on it.
5. **`homeTeamDefendingSide`** (`left` / `right`) is on every play and flips by
   period, which gives `normalize_coords` what it needs.
6. **Shift chart rows have two types.** `typeCode 517` rows (779) are shifts.
   `typeCode 505` rows (9) are goal markers, with `eventDescription` `EVG` or
   `PPG`, assist names in `eventDetails`, `duration = null` and
   `startTime = endTime`. The plan's "zero-length shifts" in this game are
   *all* goal markers; no real 517 shift had zero length.
7. **Times are `MM:SS` strings**, elapsed within the period: `timeInPeriod`,
   shift `startTime` / `endTime` / `duration`, boxscore `toi`. Staging must cast
   them to seconds.
8. **Localized text is an object**, for example `firstName: {"default": "Ben"}`.
   Abbreviations are inconsistent: `teamAbbrev` is a plain string in shifts, an
   object in standings, and `abbrev` (a string) in schedule and gamecenter.
9. **`gameState` values seen:** `FUT`, `PRE`, `FINAL`, `OFF`. In the schedule,
   same-day finished games showed `FINAL` and earlier ones `OFF`.

## Decisions

### 1. Endpoints and load pattern (accepted)

- Keep the seven planned endpoints and URLs.
- Schedule: because one call returns 7 days, a season backfill needs only
  about one call per week. The loader dedupes games on `id` and keeps the
  latest load.
- Shifts: staging keeps the raw `typeCode` and `stg_nhl__shifts` filters to
  `typeCode = 517`. The 505 goal rows are dropped there, because play-by-play
  is the source of truth for goals.
- A game counts as finished when `gameState` is `FINAL` or `OFF`. The 7-day
  re-pull covers corrections made after `FINAL`.

### 2. Scoring-credit source (accepted: play-by-play)

The plan sources `stg_nhl__scoring_summary`, and later `snap_scoring_summary`
and `fct_scoring_changes`, from the boxscore. **The boxscore no longer has a
scoring summary**, so per CLAUDE.md nothing was invented to fill the gap. Two
real sources exist:

| Option | Source | For | Against |
| --- | --- | --- | --- |
| A | New endpoint `v1/gamecenter/{id}/landing` → `summary.scoring[].goals[]` | Purpose-built summary; adds `strength`, `goalModifier`, `assists[]` and three stars; links to play-by-play on `eventId` (all 9 matched) | One more call per game (×7 re-pulls); a fourth raw game table; two sources for the same facts |
| B | Goal events already in play-by-play | No new endpoint; credit is already there (`scoringPlayerId`, `assist1/2PlayerId`); the 7-day re-pull already keeps every version for the snapshot | `strength` and empty-net status must be derived from `situationCode` (needed for strength state anyway) |

**Decision: B.** Scoring credit comes from play-by-play goal events
(`typeCode = 505`). This keeps one source of truth for goals and adds no
endpoint. The open risk is whether the league's credit changes reach the
play-by-play feed as well as the summary. Phase 2 (`fct_scoring_changes`) will
show it. If they don't, revisit this ADR and add A; its response is already
captured as a fixture (`landing_2026020510.json`), and a contract test checks
that it still joins to play-by-play on `eventId`.

## Consequences

- The planned `stg_nhl__scoring_summary` becomes **`stg_nhl__goal_credits`**:
  one row per goal event (scorer, assists, goalie in net), unnested from the
  latest play-by-play load. The planned `snap_scoring_summary` becomes
  **`snap_goal_credits`**, a check-strategy snapshot on scorer and assists.
  `fct_scoring_changes` keeps its name and reads from `snap_goal_credits`.
- No `raw.landing` table and no extra call per game. The `landing` endpoint
  stays out of `rink load`.
- `docs/PLAN.md` is updated to match.
- **Checked on 2026-12-29**, before the Phase 1 backfill, on one 2023-24
  shootout game (2023020005) and one 2023-24 playoff game (2023030141):
  - Both have the same play-by-play and boxscore shape as the sample game.
  - A shootout win adds exactly one goal to the winner's final score. Shootout
    goals are separate events with `periodType = SO`, so a goals-match-score test
    must leave them out and add one for the winner.
  - Shootout games add event type 523 `shootout-complete`, and shootout goals
    have `situationCode` values such as `1010`.
- What `situationCode` means is now confirmed: see ADR 0003. On blocked shots,
  `zoneCode` is from the blocking team's side: see ADR 0004.
