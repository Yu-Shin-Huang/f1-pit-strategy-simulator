# F1 Pit Strategy Simulator — Continuation Handoff

## Latest change: 2-second pit visibility default

Completed both 72-race reruns (144 new races). Their average-position tables
are identical to the corresponding 1-second runs. Paired audit confirms only
the threshold differs in configuration; all starting choices and control
timelines match, and zero executed car-lap actions changed in either matchup.
The threshold changes the information rule, but did not change actual choices
for these sampled seeds. Both new batches passed reload/audit/action replay.

The default reaction threshold is now 2 seconds in `FullRaceConfig` and the
game-team example helpers. Pairwise visibility remains hidden below threshold
and visible at/above it; simultaneous private pace is unchanged. Prior sections
describing the 1-second rule and archived race evidence refer to the old
configuration. The rotation CLI supports `--reaction-time` overrides (including
1 and 3 seconds). 400 regression tests pass, including exact 2/3-second
boundary tests and hidden-information tests.

Matched 2-second reruns use seeds 0–11, six rotations, stochastic-only control,
61 laps, in `reports/baseline_adaptive_reaction_2s` and
`reports/game_reaction_2s`. Old 1-second evidence is retained separately.
`full_race/reaction_comparison.py` audits configuration differences, starting
choices and control timelines against the archived 1-second runs, and writes
`reports/reaction_comparison/summary.md` and `paired_audit.json`.

## Baseline-adaptive controller follow-up

Completed fair 72-race seed 0–11 stochastic-only six-rotation run. Results at
`reports/baseline_adaptive_seeds_0_11/summary.md`: baseline-adaptive overall mean
position 1.736 versus fixed 2.167 and reactive 2.097. Its grid P1/P2/P3 means
are 1.375/1.750/2.083. Follow-reference 4208/4392 laps (95.8%), deviations
184 (2.56/race, range 0–7); differs from original fixed on 710 laps. All saved
races passed reload/audit/action replay and matched race-control timelines;
final strict adaptation log/gate audits also passed. Readable per-lap traces
show PACE costs separately from PIT costs conditional on committed pace.
`adaptation_totals.json` saves counts; `adaptation_decisions.json` saves full
stage evidence. A six-rotation seed-0 pilot is saved separately too.

`full_race/baseline_adaptive.py` adds a separate `baseline` strategy; the existing
`game` strategy is preserved. Starts on fastest nominal fixed plan. Its fallback
uses that plan's actual remaining actions from current own state, under the
same public race-control beliefs and joint current physics used by deviations.
Reference continuations use a constrained `RaceControlContinuationSolver`
subclass (new overridable `candidate_actions` hook), plus scheduled GREEN tail.
Deviation candidates use existing game responses and optimized continuations.
Gate requires >0.05 expected-position gain, or >0.5 seconds when positions tie.
After an executed pace/pit deviation the next observed actual state is used to
rebuild a legal deterministic remaining reference schedule. It does not blindly
execute the original pit stop again. Normal opponent-pace belief and limited
future interaction forecasts remain.

Batch evidence now includes `adaptation_histories`; audits check the gate,
two stage records per active lap, and executed PIT-stage action agreement.
Logs distinguish following the rolling reference from matching the original
fixed schedule. Reproduce the full fair test with research Python:
`-B -m full_race.rotated_starting_examples --baseline --stochastic-only --seeds
12 --output reports/baseline_adaptive_seeds_0_11`. It saves per-race Markdown
decision tables, all stage payoffs/visibility assumptions in
`adaptation_decisions.json`, and aggregate follow/deviation counts.

Reaction rule verified unchanged: gap <1 second hides a prior current-lap pit
commitment; >=1 second reveals it (configurable threshold, timing tolerance).
Visibility is pairwise, not transitive grouping. All pace choices are private
and simultaneous. Hidden pit commitments use beliefs, not private actual
choices; this is not a simultaneous Nash solver for close-car subgames.
398 regression tests plus 10 final focused tests passed.

## Latest follow-up: starting strategies (2026-11-23)

Latest result supersedes the small-demo ranking: stochastic-only seeds 0–11,
all six rotations, current starting policies, unchanged tyre parameters,
72 full 61-lap races. Game mean position 2.153, fixed 1.931, reactive 1.917.
Grid P1/P2/P3 means are game 2.208/2.000/2.250; fixed 1.625/2.000/2.167;
reactive 1.708/1.875/2.167. Each cell has 24 observations from 12 seed groups.
All saved evidence passed reload/audit/action replay and matched event timeline
checks. Output: `reports/starting_strategy_seeds_0_11/summary.md`. Run with
`full_race.rotated_starting_examples --stochastic-only --seeds 12 --output
reports/starting_strategy_seeds_0_11` using research Python. Random SC/VSC
remain enabled, with no scripted schedules. The CLI now supports output and
seed-count options in addition to the original seeds 42/43 two-scenario run.

After the initial unrotated demonstrations, ran 24 full-distance mixed races
with all six strategy/grid permutations, seeds 42/43, stochastic and scripted
multiple-event scenarios. Reproduce with `full_race/rotated_starting_examples.py`.
Results: `reports/rotated_starting_strategy/summary.md`; eight observations per
strategy/grid cell. Combined mean P1/P2/P3 results: game 1.125/1.125/1.250,
fixed 2.000/2.250/2.750, reactive 2.250/2.500/2.750. All 24 saved races
passed reload/audit/action replay, with matching race-control timelines per
seed across rotations. Only two seed groups per scenario: exploratory results.

Game teams now solve a simultaneous 27-profile starting-tyre game from public
grid data provided in pre-race observations. Fixed batch teams retain fastest
nominal starts. Reactive teams uniformly sample nominal starts within 2 seconds
of fastest (configurable), then rebuild pit windows for that plan. Their random
stream is derived by identity under `controller/reactive_start/{car_id}` and
stored with eligibility/threshold/seed metadata in batch evidence. Starting
decisions are still collected atomically without revealing other selections.

Implementation: `full_race/starting_game.py`; examples:
`full_race/starting_strategy_examples.py`; output:
`reports/starting_strategy/summary.md`. Starting-game rows and pure equilibrium
checks are saved per game car. No pure equilibrium uses an explicitly labeled
minimum-maximum-regret fallback, not a mixed-equilibrium solver. Public
lexicographic tie selection among pure equilibria is a modeling convention.
Payoffs use nominal strategic rivals, Normal opening pace, one joint opening
lap plus existing continuation, without knowing opponent controller types.
Original tyre parameters are unchanged: current full-distance examples still
select Hard for all game teams. Eight 61-lap mixed/all-game runs (seeds 42/43,
stochastic/multiple scripted events) passed audits and action replay. Earlier
Phase 6.6 evidence intentionally remains unchanged.

The opt-in `full_race/joint_payoff_report.py` added previously exposes all joint
pit/tyre rows, public-belief response nodes, visible commitments and selected
paths. Its reports predate the new starting policy unless regenerated.

Use this file when continuing the project in a new Codex/chat session. Start
the new session from the repository root and ask it to read this file,
`README.md`, and the relevant section of `NEXT_STEPS.md` before editing.

## Quick continuation prompt

Copy this into the new chat:

> Continue the F1 pit strategy simulator in this repository. First read
> `CONTINUATION_HANDOFF.md`, `README.md`, and `NEXT_STEPS.md`. Inspect the git
> status and existing tests before changing anything. Phases 1–4 are complete,
> Phases 1–6 are implemented and validated for the declared model; next is Phase 7.2.
> Preserve the modeling decisions and information boundaries documented in
> those files. Propose Phase 7.2 before implementing it unless I explicitly ask
> you to implement it.

## Repository and current Git state

- Repository: `https://github.com/Yu-Shin-Huang/f1-pit-strategy-simulator.git`
- Branch: `main`
- Phases 5.1 and 5.2, laptop setup, and this handoff were committed in
  `f2f6a55 Complete phase 5.2 dirty-air interactions and laptop setup`.
  The user confirmed pushing that commit to GitHub.
- Phases 5.4--5.8 were pushed in commit `2e1f7fe`; Phases 5.9--5.10 were pushed in `d132360`; the defender-friendly adjustment
  and Phases 5.11--5.12 are local.
  Phase 6.1 is the next planned task; preserve pending implementation files.
- Run `git status --short` when resuming and preserve any newer local changes.

## Setup on the new laptop

The project requires Python 3.10 or newer and currently uses only the Python
standard library.

```bash
git clone https://github.com/Yu-Shin-Huang/f1-pit-strategy-simulator.git
cd f1-pit-strategy-simulator
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

Run commands from the repository root because the code intentionally imports
both the top-level tactical model and the `full_race` package.

Optional: a TeX distribution containing `pdflatex` is needed only to compile
`COURSE_PROJECT_PROPOSAL.tex`; it is not a Python dependency.

### Verified environment on the new laptop

- Use the existing Conda environment `research`; no additional venv is needed.
- Interpreter: `/Users/emilysmart/miniforge3/envs/research/bin/python`
- Verified Python version: **3.11.18**, compatible with this project's Python
  3.10+ requirement.
- `requirements.txt` contains no third-party dependencies, so no package
  installation or version changes were needed. `pip check` passed.
- All **232 tests passed** using this interpreter.

From the repository root:

```bash
conda activate research
python -m unittest discover -s tests
```

For IDE runs, select the interpreter path above. Commands can also use that
absolute path directly when the environment is not activated.

## Project objective

The course project is evolving into a multi-agent Formula 1 race simulator.
Each team will eventually be an independent AI agent. Before the race, teams
create a base strategy; during the race, they receive only permitted public
and private observations and revise decisions lap by lap. The environment owns
physics, classification, race control, stochastic events, and later traffic
and overtaking. Non-LLM baseline controllers and game-theory logic are built
first; AI agents are intentionally deferred until the environment is stable.

## Current architecture

- Top-level `models.py`, `physics.py`, `solver.py`, `scenarios.py`, `main.py`:
  original two-car final-stint tactical simulator.
- `full_race/models.py`: immutable full-race configuration, tires, pace modes,
  race-control states, strategy state, and legal actions.
- `full_race/physics.py` and `full_race/transitions.py`: authoritative lap
  timing and state transitions.
- `full_race/solver.py`, `optimizer.py`, and `plan.py`: Bellman dynamic
  programming, starting-tire optimization, plan recovery, and strategy-family
  alternatives.
- `full_race/environment.py`: authoritative single-car execution.
- `full_race/multi_car_environment.py`: synchronized three-car environment,
  public classification, filtered team observations, and race-control gap
  transformations.
- `full_race/controllers.py`: fixed, reactive, sequential strategic, and
  race-control adaptive controllers plus the common controller contract.
- `full_race/race_control.py`: scripted and seeded-Markov GREEN/VSC/SC
  lifecycle.
- `full_race/race_control_strategy.py`: independent car-versus-nature
  continuation solver under active race control.
- `full_race/race_control_validation.py`: executable 50-lap Phase 4 gate.
- `NEXT_STEPS.md`: authoritative phased roadmap and completion record.
- `README.md`: high-level model structure and assumptions.
- `COURSE_PROJECT_PROPOSAL.tex`: course proposal, including attribution to
  Codex and distinction from cited prior work.

## Completed work

### Phase 1 — Full-race pre-race planner

Complete. Includes tire inventory, compound-specific pace/degradation/warm-up,
simple shared fuel effect, lap physics, legal pit transitions, Bellman
recursion, starting-tire comparison, plan recovery, K-best/family strategies,
pit windows, and exhaustive small-race verification.

### Phase 2 — Deterministic environment

Complete. The Bellman plan can execute lap by lap in the authoritative
environment. It includes effective tire wear separate from physical tire age,
driver pace modes, alternate strategy families, plan checking, and phase
completion validation.

### Phase 3 — Three-car controller framework

Complete. Three cars receive filtered observations and act through the same
controller interface. Public information includes classification, gaps,
compound, stint age, stops, and opponent last-lap time. Pit commitments are
sequential subject to a configurable reaction time. Decision evaluation stores
expected position and time lexicographically where the strategic controller
uses them. This is still an early strategic layer, not the final full game.

### Phase 4 — Race control

Complete and pushed. Includes GREEN/VSC/SAFETY_CAR, scripted and seeded-Markov
events, reduced wear and pit loss, Safety Car gap compression, final queue,
restart state, and independent continuation replanning. Run:

```bash
python -m full_race --validate-phase-4
```

The gate runs five deterministic 50-lap scenarios plus three seeded Markov
replays. The green base plan is Hard -> Soft -> Medium with stops on laps 20
and 33. The full suite had 230 tests after Phase 4.

Important limitation: `RaceControlAdaptiveController` strictly minimizes its
own expected remaining time. In the early Safety Car validation it waits until
the announced final SC lap because it does not predict rivals pitting and the
track-position loss from a compressed field. Do not add an arbitrary cover
heuristic. Rival response and position protection must be derived in the later
game-theory layer.

### Phase 5.1 — Track interaction parameters

Implemented locally and tested, but not yet committed/pushed at the time this
file was written. It adds immutable public `TrackInteractionParameters` to
`FullRaceConfig`, exposes the same profile to every team before the race, and
provides disabled, balanced, attacker-friendly, and defender-friendly
profiles. The disabled default preserves all earlier behavior.

The balanced synthetic profile currently defines:

- following threshold: 2.0 seconds;
- automatic close-range threshold: 0.5 seconds (revised in Phase 5.3);
- maximum aggregate whole-lap dirty-air loss: 0.30 seconds;
- maximum dirty-air effective-wear increase: 10%;
- attack gain: 0.25 seconds;
- failed-attack loss: 0.10 seconds;
- minimum failed-pass gap: 0.15 seconds;
- normalized circuit difficulty, defending advantage, and passing opportunity;
- representative overtake point and pass-exit gap for later phases.

Phase 5.1 only defines, validates, and publishes these values. It must not yet
change lap time, wear, gaps, or positions. After Phase 5.1, the complete suite
has 232 passing tests.

## Phase 5.2 — Complete locally

Implemented with user approval. `full_race/interactions.py` calculates immutable
`FollowingEffect` records from the start-of-lap adjacent car and gap. Strength
is `max(0, 1 - gap / following_threshold)` on GREEN only. The shared transition
adds the temporary loss to `LapTimeBreakdown.dirty_air_loss` and scales the
mode's wear increment, rounding the total once with Python `round` (ties to
even). Lap records retain the effect, including the starting context for
enabled profiles with zero effect. Disabled profiles retain neutral records.
Single-car execution and pre-race planning remain clean-air calculations.

Pit laps use whole-lap starting-gap exposure; extra wear belongs to the outgoing
tire, while replacement tire age and wear reset normally. Physical age still
advances by one on stay-out laps. Terminal consistency permits the configured
maximum dirty-air wear. All 241 tests pass under the research interpreter.

No new passing or ordering logic was added: existing timing crossovers still
change classification until the later pass model replaces that behavior.

## Phase 5.3 — Complete locally

User chose to remove the proposed separate Attack mode. The environment now
applies an automatic synthetic close-range benefit on GREEN, using only the
starting gap to the adjacent car ahead. Existing `attack_threshold_seconds`
now defaults to 0.5 seconds; `attack_time_gain` remains the maximum gain.
Strength is `max(0, 1 - gap / threshold)`. The gain is subtracted alongside
dirty-air loss, with no additional wear cost or new team action. Both strength
and gain are logged in `FollowingEffect`; `LapTimeBreakdown` records the gain.
Whole-lap exposure applies on pit laps too. Disabled profiles, leaders, VSC,
and Safety Car receive zero benefit. Future traffic/wear prediction is deferred;
existing pace and accumulated-wear mechanics remain. All 245 tests pass.

## Phase 5.4 — Complete locally

Background cars are abstract probability events, distinct from the three
explicitly simulated competitors. `BackgroundTrafficParameters` defaults to
disabled; enabled synthetic defaults are 30% probability and a 0.8-second
conditional delay. Use a separate configurable traffic seed. Every team sees
`shared.pit_traffic_forecast` (also `own.public.pit_traffic_forecast`). The
forecast is conditional on pitting on the current GREEN lap and the out-lap
also being GREEN. It is neutral on controlled and final laps.

Legal GREEN stops sample independent events after joint-action validation,
in stable car-ID order. Events apply once on the following GREEN lap; a
controlled out-lap cancels them. They add time, not wear. Background delay
adds to explicit dirty-air loss; proximity gain remains subtracted. Teams
see pending forecast probabilities only and their own experienced delay after
the lap; hidden draws are confined to authoritative event logs. Both single-
and multi-car environments support reset/replay and out-lap execution.

The sequential game controller projects rejoin order/gaps for each leaf and
adds one next-lap explicit traffic-time adjustment, including stay-out options.
It branches on background events (including current pending risk), weights
positions separately from times, and logs branch projections. The clean-air
continuation already includes warm-up. Future traffic wear and later-stop
traffic forecasting are deferred. GREEN continuation is an explicit forecast
assumption; private race-control schedules remain hidden. Other baseline
controllers do not newly optimize background risk. All 262 tests pass.

## Phase 5.5 — Complete locally

`full_race/passing.py` implements eligibility, an inspectable synthetic score,
a numerically stable logistic probability, and deterministic/seeded branch
selection. `FullRaceConfig.passing` defaults to `PassingParameters()` (DISABLED).
Enable DETERMINISTIC or STOCHASTIC explicitly. Eligible cars are adjacent in
the starting classification, within the 0.5-second default threshold, on GREEN,
with enabled interactions and neither pitting. Zero passing opportunity also
excludes attempts. Ineligible pairs consume no random draws.

Driver ratings remain equal; the three track factors are collapsed into one
mean difficulty. The score is relative clean-air lap time plus the follower's
proximity gain minus its dirty-air loss minus weighted difficulty. Clean-air
timing already includes tire wear, compound, warm-up, car performance, and pace.
The logistic threshold is 0, scale 0.2, and difficulty weight 0.5 seconds by
default. These values are synthetic. Deterministic selection requires score
strictly above the threshold. Stochastic mode draws from a separate seeded
passing stream. Reset and rejected-action behavior are reproducible.

`MultiCarLapResult.passing_outcomes` retains eligibility, exclusion reason,
pair, gap, score components, probability, mode/seed, draw, and selected branch.
These are authoritative diagnostics, not team observations. Crucially,
`applied_to_classification` was false in 5.5; 5.6 now applies isolated
successful outcomes as described below. Existing timing crossovers can disagree with these diagnostics
until 5.6--5.8 implement physical branch resolution. No new actions or wear
costs are added. The payoff controller's passing integration remains in 5.11.
All 278 tests pass, including 16 focused passing tests.

## Phase 5.6 — Complete locally

`full_race/successful_pass.py` applies isolated successes with proportional
pre/post-pass timing and dirty-air wear. The later pre-pass arrival anchors
pass completion, the former leader exits behind by `pass_exit_gap_seconds`,
and post-pass timing determines the finishing gap. Timing synchronization
and any 0.01-second minimum successful-gap clamp are logged in
`LapTimeBreakdown.passing_timing_adjustment`. Cumulative times, lap records,
wear, and classification remain consistent; age advances once and total wear
is rounded once. Background delay is prorated and charged once.

The snapshot `following_effect` is retained for inspection; actual segment
following effects and timing are in `PassingOutcome.successful_timing`.
Applied successes set `applied_to_classification=True`. Set
`PassingParameters.apply_successful_passes=False` for 5.5 diagnostic-only
comparison. Passing remains DISABLED by default.

Only one eligible pair with a distant third car and no projected third-car
order conflict is applied. Multiple eligible pairs or third-car following
are deferred with explicit reasons until 5.8. Isolated No Pass timing is now implemented in 5.7. There is no cooldown: next-lap counterattacks are eligible normally.
The score and random draw select a branch, never the finishing gap. Future
payoff integration remains in 5.11.

Run `python -m full_race.passing_examples`: with seed 4 and a 0.20-second
clean-air advantage, passing at 50%, 60%, and 90% gives measured finishing gaps
0.360, 0.328, and 0.232 seconds. A next-lap Push-versus-Conserve response in
the 90% example successfully counterpasses with a 0.237-second new gap.
All 291 tests pass, including 13 focused successful-pass tests.

## Phase 5.7 — Complete locally

`full_race/failed_pass.py` applies eligible isolated No Pass outcomes. The
follower pays the configured failed-attack loss (balanced 0.10 seconds), plus
any blocking delay required to keep the end gap at or above the existing
0.15-second failed-pass minimum. These costs are added once to
`passing_timing_adjustment`; the leader's timing and both cars' existing wear
are unchanged. Baseline traffic, proximity, tire, and pace effects are not
charged twice. There is no additional failure wear or cooldown.

`PassingOutcome.failed_timing` records projected gap, attempt loss, raw gap,
blocking delay, and final gap. Applied failures set
`applied_to_classification=True`. The 5.6 isolated-pair guards now cover both
branches; multiple eligible pairs, nearby third-car following, and third-car
order conflicts remain deferred to 5.8. `apply_failed_passes=False` disables
failure application for comparison; set both application flags false for
5.5 diagnostic-only behavior. Passing remains DISABLED by default.

Run `python -m full_race.passing_examples`. Seeded failed-pass examples turn
projected gaps 0.400, 0.060, and -0.300 seconds into final gaps 0.500, 0.160,
and 0.150 seconds. The last case includes 0.350 seconds of blocking delay.
All 302 tests pass, including 11 focused failed-pass tests.

## Phase 5.8 — Complete locally

`full_race/field_interactions.py` replaces isolated-pair deferral with front-
to-back resolution at a shared segment boundary for all non-pitting cars.
One battle per car per lap gives at most one actual battle in the three-car
field. A front battle suppresses overlapping attempts without extra draws;
a success updates adjacency before computing all post-event following effects.
Eligibility can resume normally next lap; there is no cooldown.

A resolved failed attempt now slows both participants: balanced synthetic
attacker and defending losses are each 0.10 seconds. Third Car gains through
ordinary cumulative timing, not a bonus. Successes and ineligible pairs receive
no defending loss. There is no additional battle-wear cost; following wear
uses actual pre/post exposure and rounds once. Background delay is counted once.

Projected catches without selected passes are blocked at the segment boundary
and finish. Passive queues use the 0.01-second positive separation; failed pairs
retain the 0.15-second minimum at the finish. A successful pair caught behind a
third car is delayed together where necessary. Pit transitions remain separate
and may change classification; controlled laps retain prior behavior.
`interaction_timings` logs actual segment context, total point adjustment,
point obstruction, final obstruction, and wear. Timing costs are in
`passing_timing_adjustment`; failed diagnostics also log `defending_loss`.
The projected failed gap now reflects segment/queue context and excludes the
explicit attacker-minus-defender losses; final blocking is logged separately.

`resolve_three_car_interactions=False` selects the legacy 5.6/5.7 isolated path
for comparison, including the former attacker-only failure cost. Default true
uses the new model when passing is enabled; passing remains DISABLED by default.
Full strategic integration remains assigned to 5.11. Shared segment boundaries
and fixed post-event following strength remain documented approximations.

Run `python -m full_race.field_examples`: both front participants lose 0.100
seconds while an unaffected Third Car closes from 4.000 to 3.900 seconds behind
the leader. Front and rear success examples also show changed adjacency and
no second simultaneous pass. The current passing_examples failed-gap outputs
supersede the earlier historical 5.7 table. All 316 tests pass, including 14
focused field tests and a 40-scenario field-invariant sweep.

## Phase 5.9 — Complete locally

This phase verifies and reports the probability model already implemented in
5.5; it does not add a new mapping or change physics/controller decisions.
`full_race/passing_report.py` provides:

- `validate_passing_probabilities`: audits recorded score-to-probability mapping,
  stochastic draw/branch agreement, deterministic threshold decisions, and
  excluded-pair zero probability/no draw.
- `format_passing_lap`: readable authoritative logs of score, probability, draw,
  branch, application status, exclusion, segment/battle/obstruction costs, wear,
  actual times, and finishing order/gaps. Teams do not receive extra observations.
- `verify_passing_replay`: fresh-environment replay of recorded joint actions,
  comparing every lap field exactly. Inputs are config, entrants, starting tires,
  and in-memory history. It distinguishes a verified prefix from a full race.
  It does not replay controller reasoning, mutate the original environment, or
  provide persistent/versioned JSON artifact export.

Run `python -m full_race.passing_log_examples`. Success example: score -0.120833,
P(pass)=35.339%, draw 0.236048, applied Pass, final gap 0.328 seconds. Failure
example: score +0.366667, P(pass)=86.216%, draw 0.956034, applied No Pass,
final gap 0.150 seconds. Both two-lap executions replay exactly. Suppressed
attempts consume no draw; point obstruction and final blocking are shown
separately. All 326 tests pass, including 10 focused report/replay tests.

Deterministic threshold mode is not expected-value evaluation. Pure weighted
branch evaluation is explicitly assigned to 5.11; large distributions remain
in Phase 6.

## Phase 5.10 — Complete locally

Run `python -m full_race.passing_sensitivity` to compare suggested synthetic
profiles and one-factor sweeps. The report itself does not retune parameters. A subsequent user-requested
profile adjustment targets about 20% defender-friendly baseline probability. Historical fitting remains deferred; this validates synthetic
behavior, not telemetry calibration.

The user's proposed 30--50% success rate is a provisional design reference
for eligible attempts, not a per-attempt clamp or a realism guarantee. The
explicit reference grid uses three gaps (0.10/0.25/0.40 seconds) and three
advantages (0/0.20/0.40 seconds/lap), equally weighted. Expected means are
37.4% balanced, 66.1% attacker-friendly, and 22.9% defender-friendly; their
uniform combined mean is 42.1%. These are mean probabilities, not observed
race success. Other scenario weights change the result; do not fit to this
small grid. Phase 6 will assess sampled rates, excluding ineligible and
suppressed attempts from the denominator.

Sweeps cover gap, pace advantage, difficulty, scale, passing point, and equal
battle losses. Reported caveats include the eligibility discontinuity beyond
0.5 seconds and scale moving probabilities toward 50% rather than always
raising them. Matched seeds 4/2/31 yield comparable full replay-verified
executions, with both successful and failed outcomes on every profile.
All 335 tests pass, including nine focused sensitivity tests.

## Phase 5.11 — Complete locally

`GameTheoryTeamController` now selects pace and pit actions independently for
each team, minimizing (expected finishing position, expected total race time).
Pace is a private best response to a fixed rival-pace belief (default Normal);
pit choices follow sequential visibility rules. This is not a Nash equilibrium.
Hidden earlier commitments use an independent legal DP-action belief while
still evaluating all own choices. Rival responses use public-only state and
pace estimates, never the team's exact private wear or chosen pace.

`game_evaluation.py` enumerates current passing and pending/new background
traffic branches with no random draws, reusing authoritative transition/field
physics. `field_timing.py` shares ordering/SC compression with execution.
Positions are weighted across branches separately from time. Current wear is
included; one next-lap traffic-time correction and clean-air/public-belief RC
continuation approximate the rest of the race. Future traffic wear and repeated
future battles remain deferred. Finish-position estimates do not integrate
all future race-control outcome distributions.

Own wear/performance are exact, rivals use public stint-based Normal wear,
visible compound history, and neutral performance estimates. No private future
schedule or environment RNG is consulted. Public-policy estimates conceal own
private pace/wear from modeled rivals as well. Pure solver caches are separate
from race execution. `payoff_history` logs both stages, candidate costs,
responses/chance branches, observations/estimates, and the selected minimum.

Run `python -m full_race.game_team_examples`: three independently instantiated
teams complete an eight-lap race with all pace modes, background traffic,
passing, and a VSC. All pit on lap 4; final gaps are 1.333 and 2.219 seconds.
`python -m full_race --three-car-game` now uses the new controller and also
completes the existing default 61-lap case (Normal-only, interactions disabled).
The legacy Phase 3 controller remains for historical baseline validation.
All 349 tests pass, including 14 focused strategic validation tests.

Defender-friendly follow-up: maximum dirty-air loss is now 0.245 seconds,
producing about 19.9% P(pass) in the 0.25-second/0.20-second-advantage baseline.
Reference-grid expected rates are now 37.4%, 66.1%, and 22.9% (42.1% combined),
not the original defender-friendly numbers. This is synthetic design tuning.

## Phase 5.12 — Completion gate implemented locally

Run `python -m full_race --validate-phase-5` (or
`python -m full_race.phase_five_validation`). Seven full team races cover
GREEN, VSC, Safety Car, partial/full commitment visibility, defender-friendly
track, Push/Conserve tradeoffs, and the default 61-lap regression. First runs
total 97 laps and 582 team decision stages. Each is repeated with fresh teams
and exactly compared, and recorded actions are separately replay-verified.

The gate audits independent team instances, legal finishes/actions, every
pace/pit table and selected minimum (expected position, expected total time),
branch probability and weighted-payoff arithmetic, exact own wear/public rival
beliefs, commitment visibility/hidden assumptions, chosen versus executed
actions, lap/time/classification/gap consistency, and battle participation.
Five physics probes cover front/rear success, failed battles slowing both cars,
Third Car's natural gain, overlap suppression, outside-range catching, and
track-profile directionality. The formatter prints evidence counts, paces,
final order/gaps, and replay results. Failures raise PhaseFiveValidationError.
The objective has not changed to gap minimization.

All 355 tests pass, including six gate tests with deliberate corrupted evidence.
This is a deterministic completion gate, not a Monte Carlo performance study
or a Nash-equilibrium/calibration claim. Phase 6.1 is the next task.

## Phase 6.6 completed for declared model; next task Phase 7.2

Full evaluator: `python -B -m full_race.phase_six_evaluation`. Saved reports in
`reports/phase6_6/summary.md`, `gate.json`, invariant matrix, per-scenario tagged
JSON/gzip full race evidence and all-lap Markdown. `python -B
verify_phase_six_evidence.py` reloads, independently audits physics/wear/payoffs,
recomputes statistics and exactly replays every saved race. `evaluation_summary`
finalizes saved audit requirements and chooses a sample with successful passes.

Completed158 saved61-lap races (9638laps): feasibility1 + ten scripted groups
x6assignments + stochastic12seedsx6 + robustness4seedsx6 + counterfactual1.
No failures/audit errors. All391tests passed plus12matrix rows. Stochastic actual
coverage:54VSCstarts30SCstarts768attempts104passes664failures4478dirtyaircar-laps.
Robustness has12retirements, no later decisions; all pace modes exercised.
Primary outcomes: game18wins/72starts meanP2.333; fixed/reactive27wins meanP1.833.
Paired game-fixed meanpositionCI[-.25,1.167] crosses0. Negative results preserved.
Seed1car1gameP3 vs fixedreplacementP1; saved payoff traces/rivalpace mismatches
are diagnostic, not unique causal proof. Full sample race61laps is printed and
saved; summary links every artifact. No commits/push performed this task.

Important practical approximation: unrestricted full Markov forecasting timed
out before lap1 under120s budget. Exact scalar GREEN DP kernel and age-free
cost caching improve speed; equivalence tests compare original Bellman values.
61-lap evaluation explicitly sets config.markov_forecast_laps=1: forecast new
events one lap ahead, then exact deterministic GREEN tyre/pace/pit tail. Active
controlled periods still modeled through duration; ACTUAL full-race physics and
events/allpace remain enabled. DefaultNone retains unrestricted forecast mode.
Full-distance tyre/pit/fuel inputs come from the documented61-lap scenario;
interactions/events remain synthetic. Sample size and horizon limitations must
remain visible; do not claim equilibrium, calibration or strategy superiority.
ResearchPython only -B, no installs/env writes. Suite~767s, feasibility~3.74s,
profile11.82swithoverhead peakRSS~495MB. Full details NEXT_STEPS6.6.

## Earlier Phase 6.1–6.5 implementation history

6.5 adds `full_race.monte_carlo`: BatchExperiment/config/identity/seed/assignment
validation, fresh independent game/fixed/reactive teams, all six permutations
and optional homogeneous matchups. Equal nominal physics/risk, same best nominal
starting compound. Default eight-lap Markov race control, seeded traffic/passing,
physics uncertainty off and retirement0. Configurable robustness variations.
Immutable in-memory race records retain configs/entries/starting choices/actions,
laps/payoff histories/final samples/retirements/errors and replay evidence.
Errors are explicit, summaries use successful-run denominators, all-DNF gives
no winner. Fixed-plan strict_wear=False only in batch tolerates physical wear
differences while keeping its schedule; historical strict default unchanged.
Reactive controller ignores retired undercut rivals. Full suite384testsPASS.
Six-race pilot passed ~8–9s/race. Complete60-race demo (seeds0–9 x6assignments,
eight laps each) passed with no failures and exact replay for every race.
Eachcontroller60starts20wins; averagepositions game2.067/fixed1.967/reactive1.967;
meantimes811.427/811.339/811.339s. ZeroDNFs because primaryrisk0. Ten matched
seed groups, not60independent seeds; no statistical superiority claim. Long61-lap
runtime not established. No dependencies installed, research Python only -B.

Before 6.5, user agreed identical nominal pace AND degradation/warmup across
cars for fair comparison. `full_race.equal_car_examples` uses equal car physics,
zero/equal retirement risk, uncertainty off, and each game team receives the
same optimal nominal starting compound rather than assigned S/M/H. Shared tyre
models remain compound-specific. Grid gaps differ; later rotate controllers.
This preliminary eight-lap module remains available alongside the 6.5 runner.

6.4 adds opt-in config.physics_uncertainty with uniform race-constant factors
degradation[.95,1.05], replacementwarmup[.9,1.1], pace[-.1,.1]s/lap.
Independent physics root/identity/factor seeds; samples are private execution
metadata in car/shared results. Environments apply sampled performance to all
transitions/passing; teams retain nominal physics and observe normal wear/timing,
without sample disclosure or automated learning. No extra wear or retirement
risk modulation. Single/multi-car reset replay supported. Example42/42/43 fresh
teams and eight-lap action replay match exactly. Research interpreter only -B,
no dependencies installed. Detailed assumptions in NEXT_STEPS6.4.
All 377 tests passed, plus six uncertainty tests rechecked after adding explicit
warm-up and passing-score assertions. No changes committed or pushed this phase.

6.3 adds opt-in all-cause retirement risk on CarEntry, 2024 presets Red Bull
6/48, Mercedes4/48, Ferrari4/48 from GP Racing Stats. Per active lap probability
is 1-(1-R)**(1/race_laps), including VSC/SC. Master-derived per-car incident
streams and all draws are recorded. A resolved-lap-boundary DNF freezes the
car and stops all subsequent pace/pit requests. Remaining field physics and
GameTheoryTeamController trees exclude it; all-DNF ends early. Payoffs remain
conditional on future survival; no incident-triggered neutralization is added.
All 371 tests passed, including late-DNF replay and SC survivor checks. Example seed2
Ferrari DNF lap6:12decision stages, none on laps7–8. Details in NEXT_STEPS6.3.

6.2 adds distribution-to-survival conversion, named/provenance circuit profile
inputs, generic GREEN hazards VSC .01/SC .015 and bounded synthetic durations
VSC (.7,.3), SC (.1,.4,.35,.15). Generic escalation disabled; legacy explicit
Markov escalation remains supported. `full_race.event_examples` prints repeated
and different seed timelines and a 2,000-race lightweight check (VSC1.006%,
SC1.582% per eligible GREEN transition). Markov continuation now accounts for
future starts; scripted forecast approximation unchanged. Fixed zero-weight
infinite-cost NaNs. 362 regression tests passed plus all four distribution tests
after adding one more forecast test. Research Python only, -B, no installations.

Phase 6.1 code has now been added directly in the project: named SHA-256 master
seed derivation, environment stream wiring, result metadata, updated passing-log
validation, reproducibility tests and `full_race.seed_examples`. Validation now
passes under the research interpreter with `-B`: 359 tests, repeated seed 42
results/payoff histories identical, and all 42/42/43 eight-lap action replays
exact. Both seeds happen to produce the same final gaps. No package installation
or environment modification was attempted. All project code/helpers
must stay in this folder. The shared research environment must not be modified
without explicit permission.

Propose unified seeded evaluation infrastructure, reusing the separate passing,
background-traffic, and race-control streams, before implementation. Preserve
matched-seed comparisons for game-theory and later AI teams, logs and replay,
and information boundaries. Phase 7 adds AI agents through the same interface;
the game-theory baseline now runs independently of those future agents.

### Original Phase 5.2 design (implemented)

The agreed direction was:

1. Evaluate only the car directly ahead; no car can follow through another.
2. Apply effects only on GREEN laps and only inside the configured following
   threshold.
3. Scale the aggregate effect continuously with gap rather than switching it
   fully on at one boundary.
4. Add temporary dirty-air time loss to the following car's current lap.
5. Increase effective wear without changing physical tire age.
6. Recalculate the end-of-lap gap from actual lap times, allowing the follower
   to drop back naturally and receive a weaker effect next lap.
7. Log the starting gap, strength, time loss, and added wear for inspection.
8. Do not introduce new position resolution or sample a pass in 5.2; existing
   timing crossovers remain temporarily supported.

The discussion about overtaking goes beyond 5.2:

- A smaller gap should later increase pass probability continuously.
- Do not wait for a raw gap to become negative before allowing a pass. A
  positive gap inside attack range can trigger a passing attempt at a passing
  opportunity.
- A negative raw projected gap means the follower caught the leader; it does
  not guarantee a pass.
- Successful and failed pass branches belong to Phases 5.5–5.7.
- On a failed pass, preserve order and use at least the configured 0.15-second
  separation rather than an impossible 0.06-second gap.
- If a pass happens partway through a lap, dirty-air exposure applies only to
  the pre-pass portion; that split-lap calculation is implemented for isolated successes in Phase 5.6.

## Modeling decisions that must be preserved

- Use “First Car” and “Second Car” in explanations unless a historical
  scenario specifically requires driver names.
- Pit on lap N means the pit loss is charged to lap N; the new tire begins lap
  N+1. Classification at the start of lap N+1 includes the completed pit.
- Physical tire age is integer laps. Effective wear is the degradation input
  and can change by pace mode, race control, and later dirty air.
- Starting tires have no warm-up penalty because the formation lap warms them.
  Replacement tires use compound-specific warm-up profiles.
- Fuel is deliberately simplified: all cars carry enough fuel and receive the
  same deterministic lap-one penalty that decreases across the race.
- Start with one new set of each compound. Same-compound pit changes remain
  disallowed in the simplified version; the roadmap records future expansion.
- Pre-race Bellman planning does not predict hidden future incidents.
  Receding-horizon controllers replan only when public events occur.
- Scripted event schedules are environment-private. Teams see only the active
  public race-control state and announcements.
- Track interaction parameters are synthetic, public, and disabled by default.
  Do not describe them as calibrated telemetry.
- No overtake should be guaranteed merely because the follower is faster or
  within one second. Catching, attacking, and passing are separate processes.
- Do not mix a position-protection heuristic into a controller whose declared
  objective is independent shortest time.

## Verification commands

Run the focused Phase 5.1 tests:

```bash
python -m unittest tests.test_full_race_models \
  tests.test_full_race_controller_runner
```

Run the full suite:

```bash
python -m unittest discover -s tests
```

Run phase gates and demonstrations:

```bash
python -m full_race --validate-phase-2
python -m full_race --validate-phase-3
python -m full_race --validate-phase-4
python -m full_race --scenario singapore-2019-full-race
```

Before committing:

```bash
git diff --check
git status --short
```

Do not discard unrelated or uncommitted user work. Use targeted edits and keep
tests deterministic.
