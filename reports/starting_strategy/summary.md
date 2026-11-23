# Starting strategy examples

Original tyre parameters; 61 laps; reactive threshold 2 seconds. Starting-game beliefs model strategic nominal rivals, not their actual controller types or private draws. Opening pace Normal; one joint opening lap followed by existing continuation. No full future battle rollout.

| Scenario | Seed | Controllers (cars 1/2/3) | Starts | Finish order | Winner margin s |
|---|---|---|---|---|---:|
| stochastic | 42 | game/fixed/reactive | 1: H1, 2: H1, 3: H1 | 1 → 2 → 3 | 9.796 |
| stochastic | 42 | game/game/game | 1: H1, 2: H1, 3: H1 | 1 → 3 → 2 | 2.476 |
| stochastic | 43 | game/fixed/reactive | 1: H1, 2: H1, 3: M1 | 1 → 2 → 3 | 4.534 |
| stochastic | 43 | game/game/game | 1: H1, 2: H1, 3: H1 | 1 → 3 → 2 | 2.460 |
| multiple | 42 | game/fixed/reactive | 1: H1, 2: H1, 3: H1 | 1 → 2 → 3 | 21.703 |
| multiple | 42 | game/game/game | 1: H1, 2: H1, 3: H1 | 1 → 3 → 2 | 1.913 |
| multiple | 43 | game/fixed/reactive | 1: H1, 2: H1, 3: M1 | 1 → 3 → 2 | 3.670 |
| multiple | 43 | game/game/game | 1: H1, 2: H1, 3: H1 | 1 → 3 → 2 | 1.913 |
