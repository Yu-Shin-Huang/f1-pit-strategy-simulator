# Average finishing position by strategy and starting grid

72 full 61-lap races: six strategy rotations × seeds (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11) × 1 scenario(s). Original tyre parameters and current starting policies; reactive tolerance 2 seconds. Pit commitment visibility threshold: 2 seconds. Each seed has the same race-control timeline across all six rotations. Passing/traffic opportunities depend on decisions and need not match. Lower average position is better. Each scenario/grid/strategy cell contains 24 observations from 12 seed groups. Rotations within a seed are dependent observations.

| Scenario | Strategy | Start P1 | Start P2 | Start P3 | Overall |
|---|---|---:|---:|---:|---:|
| combined | baseline | 1.375 (n=24) | 1.750 (n=24) | 2.083 (n=24) | 1.736 |
| combined | fixed | 1.792 (n=24) | 2.250 (n=24) | 2.458 (n=24) | 2.167 |
| combined | reactive | 1.667 (n=24) | 2.042 (n=24) | 2.583 (n=24) | 2.097 |
| stochastic | baseline | 1.375 (n=24) | 1.750 (n=24) | 2.083 (n=24) | 1.736 |
| stochastic | fixed | 1.792 (n=24) | 2.250 (n=24) | 2.458 (n=24) | 2.167 |
| stochastic | reactive | 1.667 (n=24) | 2.042 (n=24) | 2.583 (n=24) | 2.097 |

## Executed assignments

| Scenario | Seed | P1/P2/P3 strategies | Starts by car | Finish order |
|---|---|---|---|---|
| stochastic | 0 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| stochastic | 0 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 0 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 0 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 0 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 0 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 1 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 1 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 1 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 1 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 1 | reactive/baseline/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 1 | reactive/fixed/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 2 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 2 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 2 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 2 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 2 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 2 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 3 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | reactive/baseline/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | reactive/fixed/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 4 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| stochastic | 4 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 4 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 3 → 1 |
| stochastic | 4 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 4 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 4 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 5 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 5 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 5 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 5 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 5 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 5 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 6 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 6 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 6 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 6 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 6 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 6 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 7 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 8 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 8 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 8 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 8 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 8 | reactive/baseline/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 8 | reactive/fixed/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 9 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 9 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 9 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 9 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 9 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 9 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 10 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 10 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 10 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 10 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 10 | reactive/baseline/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 10 | reactive/fixed/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 11 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 11 | baseline/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 11 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 3 → 2 → 1 |
| stochastic | 11 | fixed/reactive/baseline | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 11 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 11 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |

## Baseline-adaptive decision counts

Reference is rebuilt from actual state after a deviation. Counts compare executed pace and pit action against the reference in force on that lap. Full stage-by-stage payoffs, visibility and original-fixed comparisons are saved in adaptation_decisions.json. Position threshold 0.05; tied-position time threshold 0.5 seconds.

| Seed | P1/P2/P3 | Baseline car | Follow reference laps | Deviate reference laps | Different from original fixed laps |
|---|---|---|---:|---:|---:|
| 0 | baseline/fixed/reactive | 1 | 59 | 2 | 10 |
| 0 | baseline/reactive/fixed | 1 | 57 | 4 | 11 |
| 0 | fixed/baseline/reactive | 2 | 59 | 2 | 10 |
| 0 | fixed/reactive/baseline | 3 | 59 | 2 | 9 |
| 0 | reactive/baseline/fixed | 2 | 59 | 2 | 8 |
| 0 | reactive/fixed/baseline | 3 | 58 | 3 | 10 |
| 1 | baseline/fixed/reactive | 1 | 59 | 2 | 3 |
| 1 | baseline/reactive/fixed | 1 | 56 | 5 | 8 |
| 1 | fixed/baseline/reactive | 2 | 56 | 5 | 8 |
| 1 | fixed/reactive/baseline | 3 | 60 | 1 | 4 |
| 1 | reactive/baseline/fixed | 2 | 56 | 5 | 8 |
| 1 | reactive/fixed/baseline | 3 | 59 | 2 | 5 |
| 2 | baseline/fixed/reactive | 1 | 59 | 2 | 14 |
| 2 | baseline/reactive/fixed | 1 | 54 | 7 | 18 |
| 2 | fixed/baseline/reactive | 2 | 56 | 5 | 15 |
| 2 | fixed/reactive/baseline | 3 | 56 | 5 | 16 |
| 2 | reactive/baseline/fixed | 2 | 58 | 3 | 13 |
| 2 | reactive/fixed/baseline | 3 | 58 | 3 | 14 |
| 3 | baseline/fixed/reactive | 1 | 60 | 1 | 5 |
| 3 | baseline/reactive/fixed | 1 | 60 | 1 | 5 |
| 3 | fixed/baseline/reactive | 2 | 57 | 4 | 4 |
| 3 | fixed/reactive/baseline | 3 | 59 | 2 | 2 |
| 3 | reactive/baseline/fixed | 2 | 57 | 4 | 4 |
| 3 | reactive/fixed/baseline | 3 | 59 | 2 | 2 |
| 4 | baseline/fixed/reactive | 1 | 59 | 2 | 15 |
| 4 | baseline/reactive/fixed | 1 | 59 | 2 | 15 |
| 4 | fixed/baseline/reactive | 2 | 58 | 3 | 16 |
| 4 | fixed/reactive/baseline | 3 | 58 | 3 | 15 |
| 4 | reactive/baseline/fixed | 2 | 58 | 3 | 15 |
| 4 | reactive/fixed/baseline | 3 | 59 | 2 | 13 |
| 5 | baseline/fixed/reactive | 1 | 59 | 2 | 3 |
| 5 | baseline/reactive/fixed | 1 | 59 | 2 | 3 |
| 5 | fixed/baseline/reactive | 2 | 55 | 6 | 6 |
| 5 | fixed/reactive/baseline | 3 | 59 | 2 | 5 |
| 5 | reactive/baseline/fixed | 2 | 60 | 1 | 1 |
| 5 | reactive/fixed/baseline | 3 | 59 | 2 | 2 |
| 6 | baseline/fixed/reactive | 1 | 60 | 1 | 5 |
| 6 | baseline/reactive/fixed | 1 | 61 | 0 | 0 |
| 6 | fixed/baseline/reactive | 2 | 58 | 3 | 4 |
| 6 | fixed/reactive/baseline | 3 | 61 | 0 | 0 |
| 6 | reactive/baseline/fixed | 2 | 60 | 1 | 4 |
| 6 | reactive/fixed/baseline | 3 | 60 | 1 | 1 |
| 7 | baseline/fixed/reactive | 1 | 59 | 2 | 3 |
| 7 | baseline/reactive/fixed | 1 | 59 | 2 | 3 |
| 7 | fixed/baseline/reactive | 2 | 54 | 7 | 10 |
| 7 | fixed/reactive/baseline | 3 | 59 | 2 | 5 |
| 7 | reactive/baseline/fixed | 2 | 60 | 1 | 4 |
| 7 | reactive/fixed/baseline | 3 | 60 | 1 | 1 |
| 8 | baseline/fixed/reactive | 1 | 59 | 2 | 8 |
| 8 | baseline/reactive/fixed | 1 | 57 | 4 | 9 |
| 8 | fixed/baseline/reactive | 2 | 59 | 2 | 6 |
| 8 | fixed/reactive/baseline | 3 | 59 | 2 | 7 |
| 8 | reactive/baseline/fixed | 2 | 59 | 2 | 6 |
| 8 | reactive/fixed/baseline | 3 | 57 | 4 | 9 |
| 9 | baseline/fixed/reactive | 1 | 59 | 2 | 3 |
| 9 | baseline/reactive/fixed | 1 | 60 | 1 | 5 |
| 9 | fixed/baseline/reactive | 2 | 59 | 2 | 5 |
| 9 | fixed/reactive/baseline | 3 | 57 | 4 | 7 |
| 9 | reactive/baseline/fixed | 2 | 60 | 1 | 1 |
| 9 | reactive/fixed/baseline | 3 | 60 | 1 | 4 |
| 10 | baseline/fixed/reactive | 1 | 60 | 1 | 5 |
| 10 | baseline/reactive/fixed | 1 | 60 | 1 | 1 |
| 10 | fixed/baseline/reactive | 2 | 60 | 1 | 1 |
| 10 | fixed/reactive/baseline | 3 | 60 | 1 | 4 |
| 10 | reactive/baseline/fixed | 2 | 60 | 1 | 1 |
| 10 | reactive/fixed/baseline | 3 | 59 | 2 | 2 |
| 11 | baseline/fixed/reactive | 1 | 58 | 3 | 45 |
| 11 | baseline/reactive/fixed | 1 | 58 | 3 | 45 |
| 11 | fixed/baseline/reactive | 2 | 57 | 4 | 46 |
| 11 | fixed/reactive/baseline | 3 | 54 | 7 | 45 |
| 11 | reactive/baseline/fixed | 2 | 57 | 4 | 45 |
| 11 | reactive/fixed/baseline | 3 | 57 | 4 | 45 |
