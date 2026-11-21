# Phase 6.6 results

Status: PASS (finite declared scenario coverage; no superiority claim)
Forecast model: one-lap new-event horizon; exact GREEN tyre/pace/pit tail; actual events span full race
61 scheduled laps per race; identical nominal cars and starting-tyre selection rules.

| Scenario | Completed | Failures | VSC starts | SC starts | Pass / failed battle | Dirty-air car-laps | DNFs |
|---|---:|---:|---:|---:|---:|---:|---:|
| feasibility | 1 | 0 | 2 | 1 | 2 / 11 | 74 | 0 |
| GREEN | 6 | 0 | 0 | 0 | 4 / 46 | 360 | 0 |
| VSC_early | 6 | 0 | 6 | 0 | 0 / 68 | 328 | 0 |
| VSC_middle | 6 | 0 | 6 | 0 | 4 / 46 | 244 | 0 |
| VSC_late | 6 | 0 | 6 | 0 | 4 / 46 | 356 | 0 |
| SAFETY_CAR_early | 6 | 0 | 0 | 6 | 0 / 56 | 388 | 0 |
| SAFETY_CAR_middle | 6 | 0 | 0 | 6 | 10 / 52 | 382 | 0 |
| SAFETY_CAR_late | 6 | 0 | 0 | 6 | 16 / 52 | 400 | 0 |
| multiple | 6 | 0 | 12 | 6 | 4 / 46 | 370 | 0 |
| SC_to_finish | 6 | 0 | 0 | 6 | 4 / 46 | 352 | 0 |
| VSC_to_finish | 6 | 0 | 6 | 0 | 4 / 46 | 356 | 0 |
| stochastic | 72 | 0 | 54 | 30 | 104 / 664 | 4478 | 0 |
| robustness | 24 | 0 | 30 | 12 | 24 / 200 | 1146 | 12 |

Event counts repeat each exogenous timeline across assignment rotations. They are observed coverage counts, not independent event-rate estimates.

## Stochastic controller comparison

| Controller | Starts | Position counts | Win rate (95% seed-cluster CI) | Mean position | Mean finisher gap s |
|---|---:|---|---|---:|---:|
| game | 72 | {'1': 18, '3': 42, '2': 12} | 25.0% (0.0%–50.0%) | 2.333 | 2.754 |
| fixed | 72 | {'2': 30, '3': 15, '1': 27} | 37.5% (25.0%–50.0%) | 1.833 | 2.431 |
| reactive | 72 | {'3': 15, '2': 30, '1': 27} | 37.5% (25.0%–50.0%) | 1.833 | 2.431 |

Inference uses 12 complete seed groups; all six rotations stay together. Twelve primary seeds and four robustness seeds are exploratory budgets, not a precision guarantee. See statistics.json for conditional time/gap quantiles, sample variance and paired position intervals.

## Decision diagnostic

Seed 1, car 1: game actual P3; closed-loop fixed-plan replacement P1.
Replace only game controller by fixed; fresh other controllers, same identity/exogenous seeds. Action-dependent traffic/passing opportunities can diverge. This is not a same-draw causal oracle.
Rivals assumed Normal; current interactions plus limited future interaction correction; new Markov event horizon=1, deterministic GREEN tail; future DNF excluded from payoff.
The saved per-lap alternatives show what was predicted and chosen. This single policy replacement is diagnostic and does not establish a unique cause of underperformance.

## Evidence

- [Complete sample race, every lap](sample_race_lap_by_lap.md)
- [Invariant coverage and executed tests](coverage_matrix.json)
- [All scenario statistics and gate status](gate.json)
- [Preparation/decision/replay runtime and peak memory](runtime_profile.json)
- [Saved-evidence re-audit](saved_evidence_audit.json)
- [Game payoff traces and counterfactual](decision_diagnosis.json)

Scripted schedules are hidden from teams; their scripted forecasting approximation is retained. Actual physics uses full dynamics; new Markov-event forecasts use one lap before a deterministic GREEN tail. Full-horizon Markov forecasting remains available but exceeded the initial runtime budget. No claim of universal strategy superiority, exhaustive continuous-state coverage or empirical parameter calibration.
