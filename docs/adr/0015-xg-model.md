# ADR 0015: The expected goals model

- **Date:** 2026-12-29
- **Status:** Accepted. ADR 0022 adds an input for shots inside the crease. The numbers below
  are for the model without it.

## Context

ADR 0014 defines the shots the model covers and its inputs. This record covers the model
itself: which inputs it uses, how it was tested, and how it gets from Python into SQL. The
work is in `dbt/analyses/xg_model.ipynb`.

## Options

Each model was trained on two past seasons and scored on the third, for all three past
seasons. Log loss measures how far the predicted chances are from what happened; lower is
better.

| Model | Log loss x 1,000 |
| --- | --- |
| Distance and angle | 224.76 |
| The plan's inputs: shot type, rebound and rush too | 219.47 |
| With quick follow-up | 216.73 |
| **With power play** | **216.37** |
| The same without rush | 216.43 |
| The same with curved distance and angle | 216.09 |

## Decisions

1. **The model is a logistic regression on distance, angle, shot type, rebound, quick
   follow-up, rush and power play.** Quick follow-up and power play are additions to the
   plan. Both help in every season.
2. **Rush stays.** Its gain is small but not luck: 0.063, with a 95% range of 0.023 to
   0.104 when games are resampled.
3. **No curves.** They gain little, and the SQL would be harder to read.
4. **It is trained on 2023-24 to 2025-26 only.** This season was kept for one final test,
   and is not added afterwards, so that test still describes the model in use.
5. **SQL applies it.** The notebook writes 12 coefficients to the `xg_coefficients` seed,
   and `int_shots__xg` does the sum. dbt and CI need no machine learning packages.
6. **`goals_with_xg` columns hold the goals to compare with xG.** Goals the model does not
   cover, such as those into an empty net, would make every team look better than expected.

## Result

On 51,623 shots from 2026-27, which played no part in choosing or training the model:

| Check | Result |
| --- | --- |
| Expected goals against goals | 3,660 against 3,674 |
| Log loss x 1,000 | 228.52, against 256.82 with the same chance for every shot |
| AUC | 0.755 |

An AUC of 0.755 means that a goal gets a higher xG than a shot that did not score 75.5% of
the time.

The ADR 0014 cut-offs for rebounds and rushes were chosen with this season's shots
included, so the test is not completely independent of them.

## Consequences

- xG is a rough guide for a single shot, and better over many. From past seasons, it is
  too low within 5 feet of the net (14% against 23% scored, fixed in ADR 0022) and too high
  for sharp angles (5% against 4%).
- It does not know the shooter, the goalie, or whether there was a pass or a screen.
- Shorthanded shots score about 1.2 times as often as the model says. There are few.
- After retraining, run `dbt build --full-refresh`: `fct_shot_attempts` is incremental, so
  games already loaded would keep their old xG.
- A test fails if a season's xG is more than 10% away from its goals.
