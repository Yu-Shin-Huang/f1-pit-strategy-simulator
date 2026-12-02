# Phase 7.6 live Pi pilot

Status: COMPLETE. Completed races: 12/12; shared laps: 732.
GPT-6-luna recorded token charges: $0.319387; unresolved reservation: $0.000000.

Seed 0 only; exploratory results, no statistical superiority claim. All six grid rotations per assistance condition.
Pi is the LIVE SDK. Stored legacy controller kind pi_fake does not describe the provider backend.

| Assistance | Controller | Grid | Races | Mean finish | Win rate |
|---|---|---:|---:|---:|---:|
| assisted | fixed | 1 | 2 | 2.000 | 0.0% |
| assisted | fixed | 2 | 2 | 2.000 | 0.0% |
| assisted | fixed | 3 | 2 | 2.000 | 0.0% |
| assisted | game | 1 | 2 | 1.000 | 100.0% |
| assisted | game | 2 | 2 | 1.000 | 100.0% |
| assisted | game | 3 | 2 | 1.000 | 100.0% |
| assisted | pi | 1 | 2 | 3.000 | 0.0% |
| assisted | pi | 2 | 2 | 3.000 | 0.0% |
| assisted | pi | 3 | 2 | 3.000 | 0.0% |
| unassisted | fixed | 1 | 2 | 2.000 | 0.0% |
| unassisted | fixed | 2 | 2 | 2.000 | 0.0% |
| unassisted | fixed | 3 | 2 | 2.000 | 0.0% |
| unassisted | game | 1 | 2 | 1.000 | 100.0% |
| unassisted | game | 2 | 2 | 1.000 | 100.0% |
| unassisted | game | 3 | 2 | 1.000 | 100.0% |
| unassisted | pi | 1 | 2 | 3.000 | 0.0% |
| unassisted | pi | 2 | 2 | 3.000 | 0.0% |
| unassisted | pi | 3 | 2 | 3.000 | 0.0% |

## Overall results

| Payoff assistance | Controller | Races | Mean finish | Wins | Mean gap to winner (s) | Fallbacks |
|---|---|---:|---:|---:|---:|---:|
| unassisted | pi | 6 | 3.000 | 0 | 124.922 | 0 |
| unassisted | game | 6 | 1.000 | 6 | 0.000 | 0 |
| unassisted | fixed | 6 | 2.000 | 0 | 9.903 | 0 |
| assisted | pi | 6 | 3.000 | 0 | 81.470 | 1 |
| assisted | game | 6 | 1.000 | 6 | 0.000 | 0 |
| assisted | fixed | 6 | 2.000 | 0 | 9.444 | 0 |

Elapsed: 26.4 minutes. Calls: 1,476; token charges: $0.3193875; no unresolved reservations. Both dollar thresholds remained untriggered.
Payoff tables delivered: 732. Fallback responses: 1; no paid retries. Regression tests: 455 passed.

## Scope and interpretation

- Seed 0 only and one mixed lineup; exploratory pilot, not general strategy superiority.
- All-Pi and other live lineups were not part of this authorized pilot.
- Fresh lap contexts contain stage observations and compact memory; raw starting compound models and race parameters are not repeated. Treat outcomes as controller/prompt/memory-system performance, not an isolated test of model reasoning.
- Recorded charges use provider token usage and verified list rates; not an account invoice.

Phase 7.7 should review early repeat stops, long Soft stints, optional memory use, JSON compliance, and whether public static model parameters should accompany every fresh lap context. These issues were not tuned during the pilot. Broader seed, personality and all-Pi experiments require separate paid approval.
