# Average finishing position by strategy and starting grid

72 full 61-lap races: six strategy rotations × seeds (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11) × 1 scenario(s). Original tyre parameters and current starting policies; reactive tolerance 2 seconds. Pit commitment visibility threshold: 2 seconds. Each seed has the same race-control timeline across all six rotations. Passing/traffic opportunities depend on decisions and need not match. Lower average position is better. Each scenario/grid/strategy cell contains 24 observations from 12 seed groups. Rotations within a seed are dependent observations.

| Scenario | Strategy | Start P1 | Start P2 | Start P3 | Overall |
|---|---|---:|---:|---:|---:|
| combined | game | 2.208 (n=24) | 2.000 (n=24) | 2.250 (n=24) | 2.153 |
| combined | fixed | 1.625 (n=24) | 2.000 (n=24) | 2.167 (n=24) | 1.931 |
| combined | reactive | 1.708 (n=24) | 1.875 (n=24) | 2.167 (n=24) | 1.917 |
| stochastic | game | 2.208 (n=24) | 2.000 (n=24) | 2.250 (n=24) | 2.153 |
| stochastic | fixed | 1.625 (n=24) | 2.000 (n=24) | 2.167 (n=24) | 1.931 |
| stochastic | reactive | 1.708 (n=24) | 1.875 (n=24) | 2.167 (n=24) | 1.917 |

## Executed assignments

| Scenario | Seed | P1/P2/P3 strategies | Starts by car | Finish order |
|---|---|---|---|---|
| stochastic | 0 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| stochastic | 0 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 0 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 0 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 0 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 0 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 1 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 1 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 1 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 1 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 1 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 1 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 2 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 2 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 2 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 2 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 2 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 2 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 3 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 3 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 3 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 3 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 3 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 3 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 4 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| stochastic | 4 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 4 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 3 → 1 |
| stochastic | 4 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 4 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 4 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 5 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 5 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 5 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 5 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 5 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 5 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 6 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 3 → 1 → 2 |
| stochastic | 6 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 6 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 6 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 6 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 6 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 7 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 7 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 7 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 7 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 7 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 8 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 8 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 8 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 8 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 8 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 8 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 9 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 9 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 9 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 9 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 9 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 9 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
| stochastic | 10 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 10 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 10 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 10 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 10 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 10 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 11 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 1 → 3 |
| stochastic | 11 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| stochastic | 11 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 3 → 1 |
| stochastic | 11 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 11 | reactive/game/fixed | {'1': 'M1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 11 | reactive/fixed/game | {'1': 'M1', '2': 'H1', '3': 'H1'} | 1 → 3 → 2 |
