# Phase 7.7 — seed-0 performance and behavior audit

This analysis reads the 12 completed live races. No agents, API calls, new simulations or installations were used. Analysis API cost: $0.

## Performance by starting grid and overall

Each table is one opponent combination and assistance condition. Every controller has two starts per grid slot. Overall is the equal-weight mean of the three grid means.
Rows describe results inside that matchup; they do not isolate controller strength against identical opponents. Pi faces game + fixed; game faces Pi + fixed.
Both Pi conditions face the same opponent controller types. Their realized decisions and race trajectories can differ.


### Pi/game/fixed — unassisted

| Controller | P1 avg finish | P2 avg finish | P3 avg finish | Overall | Wins / races | Mean gap (s) | Mean elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed | 2.000 | 2.000 | 2.000 | 2.000 | 0 / 6 | 9.903 | 6589.157 |
| game | 1.000 | 1.000 | 1.000 | 1.000 | 6 / 6 | 0.000 | 6579.254 |
| pi | 3.000 | 3.000 | 3.000 | 3.000 | 0 / 6 | 124.922 | 6704.176 |

### Pi/game/fixed — assisted

| Controller | P1 avg finish | P2 avg finish | P3 avg finish | Overall | Wins / races | Mean gap (s) | Mean elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed | 2.000 | 2.000 | 2.000 | 2.000 | 0 / 6 | 9.444 | 6588.676 |
| game | 1.000 | 1.000 | 1.000 | 1.000 | 6 / 6 | 0.000 | 6579.232 |
| pi | 3.000 | 3.000 | 3.000 | 3.000 | 0 / 6 | 81.470 | 6660.701 |

Pi’s mean gap is 43.452 s smaller with assistance, but every Pi finish is still P3. This is a descriptive one-seed contrast, not a causal or population-level estimate. No confidence interval treating rotations as independent seeds is reported. API response randomness was not controlled, and private pre-race plans can differ between conditions; fresh model calls are not deterministic replays.

## Where the elapsed time went

These are observed signed time components, not isolated causal effects. Pit laps use the old tyre; the destination tyre starts next lap. Initial grid offsets are included in elapsed time. All component sums reconcile to recorded elapsed time.

| Condition | Controller | Degradation (s) | Pit loss (s) | Pace adjustment (s) | Dirty air (s) | Background traffic (s) |
|---|---|---:|---:|---:|---:|---:|
| unassisted | game | 38.972 | 13.200 | -0.250 | 1.030 | 0.000 |
| unassisted | fixed | 38.785 | 22.000 | -2.300 | 2.093 | 0.800 |
| unassisted | pi | 157.277 | 44.000 | -7.433 | 0.920 | 0.000 |
| assisted | game | 38.814 | 13.200 | -0.083 | 0.969 | 0.000 |
| assisted | fixed | 38.706 | 22.000 | -2.300 | 1.807 | 0.667 |
| assisted | pi | 105.770 | 42.533 | -0.600 | 0.733 | 0.000 |

The full signed decomposition is in `time_components.csv`; it also includes fuel, warm-up, passing, race control, close-range gains and grid offsets.

## Pit, tyre and pace behavior

| Condition | Rotation | Pi grid | Pit laps | Stints (actual laps on each set) | Total degradation (s) | Final-lap degradation (s) |
|---|---:|---:|---|---|---:|---:|
| unassisted | 1 | 1 | [20, 22] | Medium: 1–20 (20), Hard: 21–22 (2), Soft: 23–61 (39) | 168.863 | 10.532 |
| unassisted | 2 | 1 | [17, 26] | Medium: 1–17 (17), Hard: 18–26 (9), Soft: 27–61 (35) | 134.224 | 9.123 |
| unassisted | 3 | 2 | [20, 23] | Medium: 1–20 (20), Hard: 21–23 (3), Soft: 24–61 (38) | 153.979 | 9.745 |
| unassisted | 4 | 3 | [18, 20] | Medium: 1–18 (18), Hard: 19–20 (2), Soft: 21–61 (41) | 186.580 | 11.386 |
| unassisted | 5 | 2 | [23, 28] | Medium: 1–23 (23), Hard: 24–28 (5), Soft: 29–61 (33) | 119.266 | 8.064 |
| unassisted | 6 | 3 | [18, 21] | Medium: 1–18 (18), Hard: 19–21 (3), Soft: 22–61 (40) | 180.751 | 11.123 |
| assisted | 1 | 1 | [17, 29] | Medium: 1–17 (17), Hard: 18–29 (12), Soft: 30–61 (32) | 76.878 | 5.443 |
| assisted | 2 | 1 | [7, 21] | Medium: 1–7 (7), Hard: 8–21 (14), Soft: 22–61 (40) | 116.530 | 7.465 |
| assisted | 3 | 2 | [17, 19] | Medium: 1–17 (17), Hard: 18–19 (2), Soft: 20–61 (42) | 143.184 | 8.421 |
| assisted | 4 | 3 | [5, 23] | Medium: 1–5 (5), Hard: 6–23 (18), Soft: 24–61 (38) | 107.205 | 6.827 |
| assisted | 5 | 2 | [17, 31] | Medium: 1–17 (17), Hard: 18–31 (14), Soft: 32–61 (30) | 79.611 | 5.960 |
| assisted | 6 | 3 | [4, 22] | Medium: 1–4 (4), Hard: 5–22 (18), Soft: 23–61 (39) | 111.210 | 7.067 |

### Recorded starting tyres and pit schedules

| Condition | Controller | Starting sets (counts) | Pit schedules (counts) |
|---|---|---|---|
| unassisted | game | H1 × 6 | lap 31: VSC, 13.2 s × 6 |
| unassisted | fixed | H1 × 6 | lap 35: GREEN, 22 s × 6 |
| assisted | game | H1 × 6 | lap 31: VSC, 13.2 s × 6 |
| assisted | fixed | H1 × 6 | lap 35: GREEN, 22 s × 6 |

These are recorded seed-0 schedules, not universal strategy rules. A VSC stop costs 13.2 s here versus 22 s in GREEN, an 8.8 s accounting difference. That is not an isolated counterfactual claim: stop timing also changes tyre use and race interactions. `car_race_results.csv` records all 36 car starts.

### Concrete decision review: unassisted rotation 1

Pi starts Medium, pits on lap 20 to Hard, then on lap 22 to Soft. Hard is used on laps 21–22; Soft is used on laps 23–61 (39 laps).
The lap-22 observation already lists Hard and Medium as used, so a third compound is not needed to meet the minimum-two rule. The original second-stop window was {'earliest_lap': 42, 'latest_lap': 47}; plans are advisory, so departure itself is not illegal.

> Pit for the soft set now: it enables a viable final stint and meets the two-compound requirement; the undercut offers a chance to close the gap.

The resulting final-lap degradation term is 10.53228 s. This is an observed consequence of the actual long stint; it does not establish the exact result of an unplayed alternative.

Race-control coverage is {'GREEN': 720, 'VSC': 12}. There is no SC in this dataset. DNF risk is disabled in these source races. Do not claim SC or DNF adaptation was evaluated.

## Payoff-table audit

732 lap decisions received validated tables. 122 accepted decisions have a conditionally dominating alternative under the displayed forecasts.
For PIT, comparison holds every rival pit tuple fixed. For PACE, it also holds each possible own pit choice fixed, because the pit decision has not yet been made. Null/infeasible or incomplete contexts are not scored as zero and cannot establish dominance.
This diagnostic assigns no rival-action probabilities and computes no Nash equilibrium. Forecasts use approximate rival wear/Normal pace and optimized individual continuations, not the actual Pi future policy or a full battle rollout. A forecast discrepancy alone does not prove an irrational decision.
351 assisted explanations mention forecasts/tables/payoffs. Mentions do not establish internal reasoning or correct use. See `payoff_audit.json` and `reason_audit.json` for reproducible flags and original short explanations.

### Explanation/forecast consistency

4 explanations explicitly say "forecast favors" a stop although staying conditionally dominates that stop in the table. These are narrow, reproducible explanation flags, not a full automatic assessment of reasoning.
A concrete example is assisted rotation 4, lap 5: Pi says "Pit now onto the required second compound while the stop is cheap; forecast favors this over staying, and Hard supports a long stint before a later Soft stop." The observed control state is GREEN, with a 22 s pit loss.
Holding both rivals at Stay/Normal, staying and pitting Hard both forecast P3; expected total time is 6562.963 s for Stay/Normal versus 6582.589 s for Pit:Hard/Normal. Staying also dominates across the other comparable rival tuples. No hidden opponent decisions were supplied to Pi for this check.

## Information, memory and reliability

- Public compound curves, pace/wear effects and other race parameters are supplied at START, not repeated in fresh PACE/PIT requests. The pre-race plan persists, but does not retain all numerical model constants.
- Accepted memory updates: 0. This is unused optional memory, not rejected memory or evidence of cross-team leakage.
- All 732 PIT requests satisfy pairwise visibility at the 2-second threshold. Stage schemas exclude private rival wear/pace. Only permitted commitments are visible.
- Fallbacks: 1/1476. The malformed assisted rotation-1 lap-8 PIT response included prose before JSON. It was charged once and fell back without a paid retry.
- Historical API token cost: $0.3193875. Analysis cost: $0. Mean/median/p95 SDK call latency: 0.944/0.854/1.414 s.

## Recommended next work — not executed

1. Agree on retaining a bounded public static model brief in every fresh decision context. Keep rival private state and future draws hidden.
2. Agree on compact history/plan-progress retention and stricter JSON output enforcement. Do not force a strategy or deliberately weaken opponents.
3. Validate any approved changes offline, freeze the controller and prompts, and keep this seed-0 pilot as development evidence.
4. Then select the final matchup(s) and number of independent seeds. If ranking candidate controllers, use common opponents and matched grids/seeds. Present a new cost estimate and obtain permission before paid validation or collection.

No final seed count is selected here. One seed supports diagnosis, not an estimate of between-seed uncertainty. Named personalities and all-Pi lineups were not tested live in this dataset.

## Evidence

`analysis.json`, `performance.csv`, `paired_conditions.csv`, `time_components.csv`, `race_reviews.json`, `payoff_audit.json`, `reason_audit.json`, and `pi_lap_timeline.csv`. Source compressed-evidence SHA256 hashes are stored in `analysis.json`.
