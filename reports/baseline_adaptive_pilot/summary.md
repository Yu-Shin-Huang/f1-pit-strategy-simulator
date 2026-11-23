# Average finishing position by strategy and starting grid

6 full 61-lap races: six strategy rotations × seeds (0,) × 1 scenario(s). Original tyre parameters and current starting policies; reactive tolerance 2 seconds. Each seed has the same race-control timeline across all six rotations. Passing/traffic opportunities depend on decisions and need not match. Lower average position is better. Each scenario/grid/strategy cell contains 2 observations from 1 seed groups. Rotations within a seed are dependent observations.

| Scenario | Strategy | Start P1 | Start P2 | Start P3 | Overall |
|---|---|---:|---:|---:|---:|
| combined | baseline | 1.000 (n=2) | 1.000 (n=2) | 1.000 (n=2) | 1.000 |
| combined | fixed | 2.500 (n=2) | 3.000 (n=2) | 3.000 (n=2) | 2.833 |
| combined | reactive | 2.000 (n=2) | 2.000 (n=2) | 2.500 (n=2) | 2.167 |
| stochastic | baseline | 1.000 (n=2) | 1.000 (n=2) | 1.000 (n=2) | 1.000 |
| stochastic | fixed | 2.500 (n=2) | 3.000 (n=2) | 3.000 (n=2) | 2.833 |
| stochastic | reactive | 2.000 (n=2) | 2.000 (n=2) | 2.500 (n=2) | 2.167 |

## Executed assignments

| Scenario | Seed | P1/P2/P3 strategies | Starts by car | Finish order |
|---|---|---|---|---|
| stochastic | 0 | baseline/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| stochastic | 0 | baseline/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 0 | fixed/baseline/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 0 | fixed/reactive/baseline | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 0 | reactive/baseline/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 0 | reactive/fixed/baseline | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |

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
