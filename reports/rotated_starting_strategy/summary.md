# Average finishing position by strategy and starting grid

24 full 61-lap races: six strategy rotations × seeds 42/43 × two scenarios. Original tyre parameters and current starting policies; reactive tolerance 2 seconds. Each seed has the same race-control timeline across all six rotations. Passing/traffic opportunities depend on decisions and need not match. Lower average position is better. Combined cells contain eight observations from two seeds repeated across scenarios, not eight independent seeds.

| Scenario | Strategy | Start P1 | Start P2 | Start P3 | Overall |
|---|---|---:|---:|---:|---:|
| combined | game | 1.125 (n=8) | 1.125 (n=8) | 1.250 (n=8) | 1.167 |
| combined | fixed | 2.000 (n=8) | 2.250 (n=8) | 2.750 (n=8) | 2.333 |
| combined | reactive | 2.250 (n=8) | 2.500 (n=8) | 2.750 (n=8) | 2.500 |
| stochastic | game | 1.250 (n=4) | 1.250 (n=4) | 1.500 (n=4) | 1.333 |
| stochastic | fixed | 1.500 (n=4) | 2.000 (n=4) | 2.500 (n=4) | 2.000 |
| stochastic | reactive | 2.250 (n=4) | 2.750 (n=4) | 3.000 (n=4) | 2.667 |
| multiple | game | 1.000 (n=4) | 1.000 (n=4) | 1.000 (n=4) | 1.000 |
| multiple | fixed | 2.500 (n=4) | 2.500 (n=4) | 3.000 (n=4) | 2.667 |
| multiple | reactive | 2.250 (n=4) | 2.250 (n=4) | 2.500 (n=4) | 2.333 |

## Executed assignments

| Scenario | Seed | P1/P2/P3 strategies | Starts by car | Finish order |
|---|---|---|---|---|
| stochastic | 42 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 42 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| stochastic | 42 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 42 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 42 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 42 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 43 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 43 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 1 → 2 |
| stochastic | 43 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 2 → 3 |
| stochastic | 43 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 3 → 2 |
| stochastic | 43 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| stochastic | 43 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 3 → 1 |
| multiple | 42 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| multiple | 42 | game/reactive/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 1 → 2 → 3 |
| multiple | 42 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| multiple | 42 | fixed/reactive/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| multiple | 42 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| multiple | 42 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 1 → 2 |
| multiple | 43 | game/fixed/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 1 → 3 → 2 |
| multiple | 43 | game/reactive/fixed | {'1': 'H1', '2': 'M1', '3': 'H1'} | 1 → 2 → 3 |
| multiple | 43 | fixed/game/reactive | {'1': 'H1', '2': 'H1', '3': 'M1'} | 2 → 3 → 1 |
| multiple | 43 | fixed/reactive/game | {'1': 'H1', '2': 'M1', '3': 'H1'} | 3 → 2 → 1 |
| multiple | 43 | reactive/game/fixed | {'1': 'H1', '2': 'H1', '3': 'H1'} | 2 → 1 → 3 |
| multiple | 43 | reactive/fixed/game | {'1': 'H1', '2': 'H1', '3': 'H1'} | 3 → 2 → 1 |
