# ADR 0022: Expected goals inside the crease

- **Date:** 2026-12-30
- **Status:** Accepted by the project owner on 2026-12-30. Adds one input to the model in
  ADR 0015.

## Context

The first expected goals model was right over a season but far too low close to the net. On
past seasons it was not trained on:

| Feet from the net | Shots | First model | Scored |
| --- | --- | --- | --- |
| 0-2 | 133 | 25% | 75% |
| 2-3 | 402 | 17% | 45% |
| 3-4 | 1,144 | 15% | 26% |
| 4-5 | 3,570 | 13% | 18% |
| 5-6 | 5,471 | 13% | 14% |
| 6-12 | 52,309 | 13-14% | 11-13% |

Between 6 and 12 feet the goal rate hardly changes, and inside 6 it shoots up. A single
slope for distance cannot do both, so it was too low inside and a little high outside. These
shots are 3% of the total and 8% of the goals.

## Options

Compared as in ADR 0015: trained on two past seasons, scored on the third. Lower is better.

| Added to the first model | Log loss x 1,000 |
| --- | --- |
| Nothing | 216.37 |
| Curved distance and angle | 216.09 |
| One over the distance | 215.98 |
| Within 5 feet or not | 215.81 |
| Feet inside 5 | 215.52 |
| **Feet inside 6** | **215.50** |
| Feet inside 7 | 215.62 |

## Decisions

1. **Add `feet_inside_crease`:** 6 minus the distance, or 0 from farther out. The crease
   reaches 6 feet from the center of the net, so the best cut-off also means something in
   hockey. Each foot inside multiplies the odds of scoring by 1.58.
2. **Shots from behind the net are treated the same.** Counting only those from in front was
   no better (215.54).
3. **Everything else stays as in ADR 0015:** the other inputs, logistic regression, and
   training on 2023-24 to 2025-26 only.
4. **A new test compares xG with goals within 6 feet, by season.** The first model fails it in
   all four.

## Result

The gain on past seasons is 0.87, with a 95% range of 0.73 to 1.02 when games are resampled,
and it holds in each season. On 51,623 shots from 2026-27, which played no part in training:

| Check | First model | This model |
| --- | --- | --- |
| Expected goals within 6 feet, against 315 scored | 215 | 308 |
| Expected goals in all, against 3,674 scored | 3,660 | 3,666 |
| Log loss x 1,000 | 228.52 | 227.11 |
| AUC | 0.755 | 0.758 |

The first model was tested on these shots too, and its weakness near the net was found on past
seasons only.

## Consequences

- Expected goals for every shot changed, so xGF% and goals above expected did too. A team's 5v5
  xGF% this season moved by 0.3 points on average and 0.7 at most.
- It is still low within 2 feet (62% against 75%), where there are about 40 shots a season.
- It is still high for sharp angles (5% against 4%). An input for degrees past 45 would bring
  log loss down to 215.22. It is left for later, to change one thing at a time.
- Part of the steep rise may come from how locations are recorded, for example if a scorer
  places goals closer to the net than saves. The feed cannot show that.
