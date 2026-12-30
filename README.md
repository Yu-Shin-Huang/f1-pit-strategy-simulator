# F1 Full-Race Strategy and Multi-Agent Simulator

Moving to a new machine or chat session? Read `CONTINUATION_HANDOFF.md` first;
it records the current Git state, setup commands, completed phases, modeling
decisions, and the exact next task.

The [experiment error register](reports/experiment_error_register/summary.md)
records live provider/transport failures and response-format problems, with
deduplicated CSV/JSON evidence and draft final-report prose. It separates
observed repairs/corrections/fallbacks, superseded records, synthetic tests and
selected strategic-quality cases. Rebuild it offline with
`python -B -m scripts.build_experiment_error_register` (no API calls).

The current Pi baseline uses `full_race.agent_baseline.baseline_agent_settings()`:
the earlier v5 prompt with payoff tables and public tyre physics, plus free local
format repair and no paid corrections. The explicit table-reading experiment
is retained separately. See [rollback validation](reports/previous_prompt_restored/summary.md).
No new live run is authorized by selecting this configuration.

Agent recovery safeguards are documented in
[the offline recovery report](reports/provider_recovery/summary.md). Future live
runs checkpoint requests, responses, validated actions/memory and environment/RNG
state. Resume verifies saved decisions locally and preserves the original budget;
it does not authorize paid calls. Structured diagnostics are redacted, SDK retries
stay disabled, and separately authorized transient retries default to zero.

Optional race-constant physics uncertainty is configured through
`FullRaceConfig.physics_uncertainty`. Run `python -B -m full_race.uncertainty_examples`
in the research environment for seeded examples and exact replay. The environment
samples degradation, replacement-tyre warm-up and pace factors; team decisions
use nominal physics. The ranges are synthetic and disabled by default.

Matched-seed controller comparisons are available through
`python -B -m full_race.monte_carlo --seeds 1` (six eight-lap races) or
`--seeds 10` (60 races). Equal nominal cars share pace, degradation, warm-up
and tyre inventory; game-theory, fixed-plan and reactive controllers rotate
through all starting positions. The Python `run_batch` API retains individual
race evidence and errors in memory, verifies action replay, and reports basic
successful-run summaries. Physics variation and equal retirement risk can be
enabled through experiment configuration. These synthetic demonstrations do
not establish statistical superiority or long-race runtime.

Phase 6.6 full-distance evaluation is available with
`python -B -m full_race.phase_six_evaluation`. It saves actual scenario coverage,
seed-cluster statistics, invariant checks, compressed data-only race evidence,
and full lap-by-lap reports under `reports/phase6_6`. The 61-lap evaluation uses
the documented full-distance tyre/pit/fuel inputs with all pace modes and
interactions enabled. To keep decisions practical it explicitly limits new
Markov event forecasts to one lap before the exact deterministic continuation;
actual events and physics run across the whole race. `markov_forecast_laps=None`
retains unrestricted event forecasts. This approximation and scripted-forecast
limitations are recorded in the reports. Run `python -B verify_phase_six_evidence.py`
to reload, independently audit and replay saved races.

This project is growing from a two-car pit-window game into a complete Formula
1 race-strategy simulator. The final system will run a shared race environment
for several competing teams. Each team controller will create a pre-race plan,
observe the race lap by lap, and decide whether to stay out, pit, change tire,
push, or conserve.

The environment—not the team agents—owns the physical truth. It applies tire
degradation, fuel effects, pit loss, traffic, overtaking, Safety Cars, VSCs,
incidents, and legality. This allows fixed plans, rule-based controllers,
game-theory controllers, and independent AI agents to compete through the same
interface.

The deterministic single-car pre-race planner is complete. Race models, lap
physics, immutable transitions, terminal legality, Bellman optimization,
starting-tire comparison, plan recovery, and exhaustive verification are
implemented. Phase 2.1 is also complete: a deterministic environment now
executes validated actions one lap at a time. Phase 2.2 confirms that recovered
Bellman plans successfully execute through the controller/environment
interface with identical state and timing results. Phases 2.3 through 2.5 add
verified repeated pit stops, deterministic car-specific performance, and
driver pace modes with effective tire wear.

## High-level system

```text
                    RACE CONFIGURATION
          track, laps, tires, rules, pit loss
                            |
                            v
                 PRE-RACE STRATEGY PLANNER
       choose starting tire, stops, compounds, pit laps
                            |
                            v
                 baseline plans and contingencies
                            |
                            v
        +---------------------------------------------+
        |          AUTHORITATIVE RACE ENVIRONMENT     |
        |                                             |
        |  physics -> positions -> observations       |
        |      ^                         |            |
        |      |                         v            |
        |  validated actions <- team controllers      |
        |                                             |
        |  repeat once per lap until classification   |
        +---------------------------------------------+
                            |
                            v
                  RESULTS AND EVALUATION
       finish order, gaps, strategy changes, legality,
          win rate, variance, and decision quality
```

The simulator is constructed in layers so each layer can be tested before the
next source of complexity is introduced.

## 1. Race configuration and tire inventory

`FullRaceConfig` contains shared race inputs:

- Race distance and track base time
- Pit-lane time loss
- Shared fuel-load effect
- Soft, Medium, and Hard performance models
- Physical tire sets and their initial ages
- Minimum-compound and maximum-stop rules

Tires are physical sets, not unlimited compound labels. A set has a unique ID,
compound, availability, and initial age. Selecting it consumes it from the
remaining inventory.

For the first deterministic model, every ordinary dry-weather pit stop must
change compound. `Medium -> Medium` is not a legal action, while
`Medium -> Hard -> Medium` is legal. Same-compound emergency replacements can
be introduced later when punctures, damage, or special race-control events are
modeled explicitly.

## 2. Deterministic lap physics

The current full-race lap calculation is:

```text
lap_time = track_base_time
         + shared_fuel_penalty(lap)
         + compound_pace_offset
         + car_clean_air_pace_offset
         + (alpha * effective_wear + beta * effective_wear^2)
             * car_degradation_multiplier
         + warmup_penalty * car_warmup_multiplier
         + driver_mode_adjustment
```

Each compound has a different pace offset, linear degradation coefficient,
quadratic degradation coefficient, and warm-up profile. The quadratic term
allows degradation to accelerate late in a stint.

Each car has a deterministic performance profile. A negative clean-air pace
offset makes it faster on every lap, the degradation multiplier represents
how strongly the car wears each compound, and the warm-up multiplier changes
only its post-stop warm-up loss. The default profile is neutral (`0.0`, `1.0`,
`1.0`), so existing reference results are unchanged.

The current pre-race model is deterministic: the same state always produces
the same lap time. This makes strategies reproducible and permits dynamic
programming to cache equivalent future states.

Physical tire age and effective wear are separate. Physical age advances by
one completed lap, while effective wear advances according to the selected
driver mode. Wear is stored as an integer (`100` units equals one Normal lap)
to keep Bellman cache keys exact. The optional synthetic three-mode profile is:

| Mode | Immediate adjustment | Wear increment |
| --- | ---: | ---: |
| Conserve | +0.25 s | 80 units |
| Normal | 0.00 s | 100 units |
| Push | -0.20 s | 130 units |

Wear is added after timing the current lap, so Push is faster immediately but
increases degradation on later laps. Existing and historical configurations
enable only Normal by default; controlled scenarios can enable all three modes
for joint tire-and-pace optimization.

### Simplified fuel

Every car is assumed to start with enough fuel to finish. Fuel quantity is not
a team decision. One shared time penalty is largest on lap 1 and decreases as
fuel burns off, so all teams receive the same fuel effect.

### Simplified warm-up

Temperature is represented by a discrete compound-specific penalty profile.
For example, Hard `(1.0, 0.5)` loses one second on its first racing lap and
half a second on its second. Starting tires are assumed to be prepared and do
not receive this out-lap penalty.

## 3. State and action model

The dynamic-programming state stores only information that can change the best
future strategy:

```text
next lap to run
current physical tire set
current tire age
effective tire wear units
remaining tire-set inventory
compounds already used
stops completed
warm-up profile step
```

Accumulated elapsed time is not part of the state. The planner calculates the
minimum remaining time from the state.

The current race actions are:

```text
Stay Out + driver pace mode
Pit(selected physical tire set) + driver pace mode
```

The action generator rejects unavailable or consumed sets, final-lap stops,
excess stops, and consecutive same-compound stints.

## 4. Pit timing convention

If a car chooses to pit on lap `L`:

1. It completes lap `L` on its old tire.
2. Pit-lane loss is added to lap `L`.
3. The selected physical tire set is consumed.
4. Lap `L + 1` starts on the selected tire at its configured initial age.
5. The new tire begins at the first step of its warm-up profile.

After every car completes lap `L`, a future multi-car environment will sort
cumulative elapsed times to determine the order at the start of lap `L + 1`.

## 5. Pre-race dynamic programming

The first planner answers:

> Before lap 1, which starting tire, compound sequence, number of stops, and
> exact pit laps minimize legal total race time?

For a state `s`, the Bellman recurrence is:

```text
V(s) = minimum over legal actions a (
           immediate_time(s, a) + V(next_state(s, a))
       )
```

The base case occurs after the final racing lap:

```text
V(legal finish)   = 0
V(illegal finish) = infinity
```

A legal finish has zero remaining time because the final lap was already
charged by the transition into the terminal state. A finish that violates the
minimum-compound rule receives infinity, causing that entire strategy branch
to be rejected.

The Bellman solver memoizes each immutable state and stores both its minimum
remaining time and exact best action. Stable action ordering provides
deterministic tie-breaking. If all continuations are illegal, the state has an
infinite value and no best action.

### Starting-tire optimization

The implemented starting optimizer:

1. Requires one available new Soft, Medium, and Hard set for Phase 1.
2. Creates one lap-1 state for every legal starting tire set.
3. Uses formation-lap preparation to waive starting-tire warm-up penalties.
4. Runs one shared Bellman solver from all three initial states.
5. Adds no separate starting cost because lap 1 is evaluated normally.
6. Retains every comparison and selects the lowest finite total time.

## 6. How strategies are represented

The project distinguishes four related concepts:

| Concept | Example | Meaning |
| --- | --- | --- |
| Compound family | `Medium -> Hard` | Broad tire sequence and stop count |
| Exact path | Pit Hard on lap 22 | Complete lap-by-lap decision sequence |
| Isolated pace window | Laps 20-24 | Nearby stops with similar single-car times |
| Tactical plan | Undercut on lap 20 | Rival-relative timing and intent |

Exact pit timing is always retained. Stops on laps 20 and 24 are not discarded
as duplicates merely because both produce `Medium -> Hard`.

An undercut or overcut cannot be identified by a single-car planner. It only
exists relative to a particular rival, current track order, and rival stop:

- **Undercut:** pit before the rival and use fresh-tire pace.
- **Cover:** respond to the rival's stop to protect track position.
- **Overcut:** stay out after the rival pits and stop later.
- **Independent:** stop timing is not primarily a response to that rival.

The multi-car game-theory layer will assign these labels. A pace-based pit
window only says which laps have similar isolated elapsed time; it does not say
that those laps are tactically equivalent.

### Recovered Phase 1 plans

The planner follows the cached Bellman policy for all three starting choices
and produces one conditional optimum for starting Soft, Medium, and Hard. It
ranks those plans, marks the overall winner, and reports exact lap actions,
physical tire sets, pit laps, stint boundaries, tire ages, cumulative times,
and an additive physics breakdown. These three results are not yet the global
best three paths because two near-optimal paths may share one starting
compound; the best-`K` extension remains planned for Phase 2.

### Independent exhaustive validation

For races of at most six laps, a separate depth-first enumerator evaluates
every legal exact action sequence without Bellman values or memoization. It
compares the fastest time and exact path against Bellman for each starting
compound and for the overall winner. The six-lap guard prevents accidentally
running exponential enumeration on a full Grand Prix. Validation reports also
record the number of legal strategies, Bellman evaluated states, and cache
hits.

## Historical full-distance case: Singapore 2019

The first full-distance scenario is a deterministic green-flag model of the
61-lap 2019 Singapore Grand Prix. Official records show Vettel stopping on lap
19, Leclerc stopping on lap 20, and Vettel winning; the leading group used the
Soft-to-Hard family.

Run the concise full-race comparison with:

```bash
python3 -m full_race --scenario singapore-2019-full-race
```

Add every lap of the winning policy with:

```bash
python3 -m full_race --scenario singapore-2019-full-race --lap-by-lap
```

Show isolated narrow (0.25 s) and broad (1.00 s) pit windows for the best
plan in each of the top strategy families with:

```bash
python3 -m full_race --scenario singapore-2019-full-race --pit-windows 3
```

For each stop, the analysis keeps the compound family and every other stop lap
fixed, tries every legal candidate lap, and re-optimizes driver modes. These
windows describe single-car elapsed-time flexibility; they do not prevent a
later live controller from pitting outside the window in response to a rival,
traffic, or race control.

Run the executable Phase 2 completion gate with:

```bash
python3 -m full_race --scenario singapore-2019-full-race --validate-phase-2
python3 -m full_race --scenario singapore-2019-full-race --validate-phase-3
```

The gate executes every returned conditional, exact, family, and pit-window
plan through the same environment, requires its predicted and executed values
to match, and challenges illegal actions at every reachable lap without
allowing rejected actions to mutate state.

## Synchronized three-car environment

Phase 3 begins with one shared race clock coordinating exactly three one-car
entrants. Each car retains an independent strategy state, tire inventory,
performance profile, elapsed time, and history. A joint lap validates one
action per car before committing any result, so an illegal action rejects the
whole lap without partial state changes. With interactions disabled, every
car's output exactly matches the existing single-car environment.

Team observations expose exact private state only for the team's own car.
Competitors reveal their visible compound, stint length, stop count, and finish
status but not exact wear, remaining physical sets, or elapsed-time internals.
Positions, gaps, traffic, and overtaking deliberately remain for later Phase 3
and Phase 5 work.

The environment now classifies the three cars before lap 1 and after every
joint lap. Ranking uses completed distance, then cumulative elapsed time, with
the previous order retained for timing ties. Public classification includes
position, gaps to the leader/ahead/behind, and positions gained or lost. Pit
loss can therefore change the next lap's starting order. Until Phase 5 adds a
pass model, a normal-lap timing crossover temporarily counts as an automatic
position change.

Controllers now connect through a common immutable interface. Each controller
selects a starting tire from its private pre-race observation and returns one
structured race decision per lap containing an action, explanation, and
optional strategy label. The multi-car runner gathers all three decisions from
the same snapshot, validates ownership and legality, and advances the joint
lap only when every output is valid. Its decision log joins each explanation
to the resulting lap time, pit loss, position, and gap.

Opponent timing screens expose the previous completed lap time and whether it
included a pit stop, in addition to position, gaps, compound, stint length, and
stop count. They continue to hide exact wear, physical tire inventory, driver
mode, internal lap-time components, and future strategy.

Run the first complete three-car controller baseline with:

```bash
python3 -m full_race \
  --scenario singapore-2019-full-race \
  --three-car-fixed
```

This assigns the conditional Soft-, Medium-, and Hard-start Bellman optima to
three strict fixed-plan controllers. They select their planned starting sets,
execute the exact stored pit laps and modes, and log every explanation. They do
not react to positions, rivals, or visible lap times; deviations from the
expected private tire state are rejected rather than replanned.

The next baseline is plan-aware but deliberately simpler than game theory.
`PlanAwareReactiveController` follows its DP plan unless the car that was
directly behind pits and creates a credible undercut. It may advance the next
planned stop only when the response lap is inside the early portion of that
stop's existing broad pit window. A one-lap estimate compares the controller's
planned worn-tire pace with the rival's visible fresh-compound pace; the stop
is covered only when that gain can erase the retained pre-stop gap. An early
cover consumes the originally planned physical set and suppresses the target
stop, while deterministic fallbacks keep every returned action legal. Because
a trailing rival commits later in track order, its stop is observed and
answered on the following lap. A leader's earlier current-lap
commitment can now be observed by an eligible following car through the Phase
3.6 sequential protocol.

Each controlled lap now has two decision stages. All cars privately select
their pace mode from the same start-of-lap snapshot. Pit decisions are then
committed in the current classification order. Later cars see only earlier
public commitments for which their timing separation meets the configured
reaction time; the default is 1.0 second, while zero gives a perfect-information
leader--follower game. A public commitment reveals pit or stay and the selected
compound, but hides the physical set, pace, internal wear, inventory,
explanation, and unexecuted outcome. The runner logs the exact visible tuple,
combines pace and pit choices, and submits all three final actions to the
environment atomically.

The game-theory baseline adds `SequentialGameTheoryController`. For the current
lap it enumerates stay out and every legal compound stop for each car, then
values each complete three-car action leaf as cumulative time plus authoritative
immediate physics plus a Bellman continuation. One predicted finish-time vector
is stored per leaf, and the predicted positions are obtained by sorting that
vector. Backward induction resolves the third car, then the second car, then
the first car. Exact private state is used only for the controller's own car;
rival states are reconstructed from public compound and stint history using
the shared normal-wear assumption. A follower missing any earlier commitment
under the reaction-time rule follows its independent plan rather than receiving
hidden information.

Run the three-car game-theory baseline with:

```bash
python3 -m full_race \
  --scenario singapore-2019-full-race \
  --three-car-game
```

The current model produces:

| Starting tire | Conditional optimal family | Pit lap | Predicted time |
| --- | --- | ---: | ---: |
| Hard | Hard -> Medium | 36 | 6559.588 s |
| Medium | Medium -> Hard | 25 | 6560.189 s |
| Soft | Soft -> Hard | 18 | 6567.625 s |

The unconstrained counterfactual therefore selects Hard-to-Medium. Conditional
on the historically used Soft start, it selects Soft-to-Hard and stops on lap
18, close to the observed lap-19/lap-20 window. This comparison is more useful
than forcing the model to reproduce history: the Hard-start result exposes the
importance of future start rules, track position, traffic, dirty air,
overtaking difficulty, and Safety Cars.

Race distance, classification, and pit laps come from official F1 and FIA
records. The base time, fuel effect, net pit loss, degradation coefficients,
and warm-up profiles are transparent estimates informed by the official lap
analysis, not official Pirelli or team telemetry. The modeled total excludes
race-control and traffic effects and should not be compared directly with the
classified elapsed time.

Sources:

- [Official F1 race result](https://www.formula1.com/en/results/2019/races/1014/singapore/race-result)
- [Official FIA pit-stop summary](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racepitstopsummary_v01.pdf)
- [Official FIA race lap analysis](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racelapanalysis_v01.pdf)
- [F1 team reports confirming the Soft-Hard leading strategy](https://www.formula1.com/en/latest/article/what-the-teams-said-race-day-in-singapore-2019.4rRz5ZFx22xuAL6AeirgNK.4rRz5ZFx22xuAL6AeirgNK)

## 7. Executable race environment

The implemented Phase 2.1 environment wraps the shared transitions in the
following lap-by-lap loop:

```text
environment builds observation
             |
             v
team controller selects an action
             |
             v
environment validates the action
             |
             v
environment resolves physics and events
             |
             v
positions, gaps, tires, and race history update
```

The environment is the only component allowed to advance race state. A
controller proposes an action but cannot directly set its lap time, tire wear,
position, Safety Car state, or pass outcome.

Environment truth is not the same as public information. Internally, the
environment retains the exact tire state required by physics. Its public
snapshot exposes only the visible compound and physical laps in the current
stint. The own-team observation additionally includes its physical set,
inventory, total physical tire age, compounds used, elapsed time, and legal
actions. It also receives exact effective wear in the current deterministic
baseline. Public observations expose physical stint length but not effective
wear, exact warm-up implementation, or future degradation.

Car-specific clean-air pace, degradation, and warm-up parameters are active in
both planning and execution. A recovered plan retains the profile used by
Bellman optimization, and the execution checker rejects a mismatched profile.
The exact values remain hidden from public observations. The initial multi-car
baseline will still give every team the neutral profile so that unequal cars
are introduced only as a controlled experiment.

A fixed-plan controller now submits each stored Bellman action when its planned
lap arrives. The environment does not know the pit schedule: it only validates
and executes the controller's `Stay Out` or `Pit(set)` request. An execution
checker confirms every lap, state transition, and total time against the plan
before multiple cars are introduced.

## 8. Physical tire age and effective wear

The deterministic planner currently assumes Normal driving, so tire age and
effective wear are equal. The later environment will separate them:

```text
physical_tire_age: completed physical laps
effective_tire_wear: normal-lap-equivalent accumulated wear
```

Degradation will use effective wear:

```text
degradation = alpha * effective_tire_wear
            + beta * effective_tire_wear^2
```

Driver modes will trade immediate pace against future wear:

| Mode | Example pace effect | Example wear added |
| --- | ---: | ---: |
| Conserve | +0.40 s | 0.80 |
| Normal | 0.00 s | 1.00 |
| Push | -0.50 s | 1.50 |

Physical age always advances by one completed lap. The selected mode's wear is
added after timing the current lap, so pushing is faster now but increases
future degradation.

## 9. Multiple cars and strategy controllers

The first multi-car version will use three cars, representing three teams with
one car each. Every car will have its own pace, tire inventory, cumulative
time, position, gaps, and private controller state.

All controllers will implement the same contract:

```text
public observation -> controller -> structured action
```

Development will introduce controllers in this order:

1. Fixed pre-race plan
2. Rule-based adaptive strategy
3. Game-theory strategy using full-race continuation values
4. Independent AI team agents

At each relevant pit decision, the game-theory controller will retain exact
action timing, simulate rival responses, and use the full-race planner for the
future portion of each choice. This is where undercut, cover, and overcut
alternatives become meaningful.

## 10. Race-control, traffic, and passing

The environment will be extended in controlled stages:

- `GREEN`, `VSC`, and `SAFETY_CAR` race-control states
- Reduced pit loss under VSC or Safety Car
- Field compression and restart behavior
- Pit-exit traffic and dirty-air loss
- Catching as a separate process from passing
- Attacker, defender, DRS, tire, and circuit passing effects
- Deterministic passing first, followed by seeded probabilities
- Crashes, retirement, and incident-triggered race control

This keeps strategy consequences inside the environment instead of using a
fixed traffic penalty or assuming that a faster following car always passes.

Phase 4.1 provides the public race-control state layer. Each start-of-lap shared
observation exposes only `GREEN`, `VSC`, or `SAFETY_CAR`, elapsed controlled
laps, whether the period ends after this lap, and whether a green lap is a
restart. Exact remaining duration and the sampled next state are not placed in
team observations. Decision records retain the same public status.

Phase 4.2 implements VSC physics through configurable `VSCParameters`. A VSC
lap uses a common controlled target, reduced effective tire wear, and a reduced
net pit loss while physical tire age still advances. The state on the pit
action's lap controls its loss: a stop on the final VSC lap keeps the VSC
reduction even if the following lap is green. The environment supplies the
active status to the transition, whereas planner transitions default to green,
so the pre-race Bellman plan does not automatically exploit future scripted
events.

Phase 4.3 supports deterministic scripted control for historical replay and a
seeded Markov mode for experiments. Markov continuation probabilities depend
on consecutive controlled laps, so an early Safety Car is likely to continue
while a later one is increasingly likely to end. The next state is sampled
before current-lap decisions solely to provide the public "in this lap"
announcement. That final lap still uses Safety Car timing, reduced wear, and
reduced pit loss; the following lap is a green restart. Pit results first form
a provisional classification, after which gaps compress without changing that
order. The announced final lap completes the queue and records each car's
compression gain in its authoritative timing history.

Phase 4.4 adds independent race-control strategy adaptation. The reusable
`RaceControlContinuationSolver` evaluates every legal current action using the
active controlled-lap physics, then applies Bellman decisions and public
race-control chance nodes until the event ends. Green continuation reuses the
original full-race Bellman solver, so future incidents are handled by
receding-horizon replanning rather than hidden schedule knowledge. The
`RaceControlAdaptiveController` can move a stop, select another remaining
compound, or execute a different stop count, and retains all alternatives and
expected times in an auditable decision history. This remains a single-car MDP
against probabilistic nature. A later strategic layer will reuse these values
at multi-player game-tree leaves rather than implementing another continuation
optimizer.

The Phase 4 integration gate runs five fixed 50-lap scenario games (green,
early/late VSC, and early/late Safety Car), repeats each for determinism, and
audits event timing, independent minimum-time decisions, controlled pit loss,
Safety Car queue compression, and restarts. It does not force a competitive
cover response: rival pit predictions and the track-position cost of waiting
belong to the later game-theory layer. The gate also replays three Markov seeds
exactly:

```bash
python -m full_race --validate-phase-4
```

Phase 5 begins with a public circuit-interaction contract. A disabled default
keeps all earlier results unchanged, while balanced, attacker-friendly, and
defender-friendly synthetic profiles describe following range, attack range,
whole-lap dirty-air loss, added wear, attack gain, passing difficulty, defense,
and later pass-resolution geometry. The balanced profile caps aggregate
dirty-air loss at 0.30 seconds per lap and reserves a 0.15-second minimum gap
for a failed pass. Phase 5.1 defines these assumptions. Phase 5.2 now applies
deterministic following effects in the multi-car environment when enabled.
Only the car directly ahead at the start of a GREEN lap contributes, with
strength `max(0, 1 - starting_gap / following_threshold)`. The lap receives
`strength * maximum_dirty_air_time_loss`; its mode-dependent wear increment
is multiplied by `1 + strength * maximum_dirty_air_wear_increase` and rounded
once to integer units using Python's ties-to-even rule. Physical age remains
separate, and added wear affects subsequent laps. Pit laps apply whole-lap
exposure to the outgoing tire before resetting replacement-tire wear.

`EnvironmentLapRecord.following_effect` logs the neighbor, starting gap,
strength, time loss, and added wear. The timing breakdown includes
`dirty_air_loss`; gaps evolve from actual times. VSC/SC effects are zero.
The default disabled profile and clean-air planner retain prior behavior.
Phase 5.3 adds an automatic synthetic close-range benefit, with no Attack
action. The existing `attack_threshold_seconds` defaults to 0.5 seconds;
`max(0, 1 - starting_gap / threshold) * attack_time_gain` is subtracted from
lap time alongside dirty-air loss. There is no separate wear charge. The
benefit is zero for leaders, disabled interactions, VSC, and Safety Car.
Whole-lap starting-gap exposure applies on pit laps too. Diagnostics retain
`close_range_strength` and `close_range_time_gain`; the timing breakdown
records the positive gain and subtracts it from the total. Team choices remain
pit strategy and pace strategy. Future traffic-wear prediction is deferred.
Pass resolution remains future work; existing timing crossovers still change
classification. Run focused verification with
`python -m unittest tests.test_full_race_interactions`.

### Background pit-exit traffic (Phase 5.4)

The three competitors are simulated directly; unmodeled cars create a separate
probabilistic out-lap delay. Enable it on an existing configuration with:

```python
from dataclasses import replace
from full_race.models import BackgroundTrafficParameters

config = replace(config, background_traffic=BackgroundTrafficParameters(
    enabled=True, probability=0.30, delay_seconds=0.80, seed=42,
))
```

These are synthetic parameters. The default is disabled. Before each lap,
`observation.shared.pit_traffic_forecast` gives every team the same probability
and conditional delay if it pits now. The following out-lap must also be GREEN.
VSC/SC pit laps and the final lap have neutral forecasts. The single-car view
provides the same forecast through `observation.public.pit_traffic_forecast`.

After valid pit commitments, a dedicated seeded stream samples outcomes.
A sampled delay applies once on the next GREEN lap; a controlled out-lap
cancels it. Explicit dirty-air loss and background delay add together, with
the close-range benefit subtracted normally. No background wear cost is added.
Teams see pending forecasts, never upcoming draws or outcomes. After a lap,
they see their own `last_background_traffic_loss`. Authoritative records keep
`sampled_traffic`, `resolved_traffic`, and the `background_traffic_loss` timing
component. Reset reproduces draws independently of the race-control stream.

The sequential game controller adds one next-lap traffic-time estimate to
its existing clean-air continuation. Each joint-action branch projects rejoin
gaps, then evaluates independent background-event branches. Expected positions
and times are weighted separately. For a 1-second rejoin gap, balanced dirty
air adds 0.15 seconds and 30% of a 0.8-second background delay adds 0.24 seconds:
0.39 seconds of expected additional time. Actual background delay is zero or
0.8 seconds. Replacement-tire pace and warm-up remain counted once in the
continuation. Estimates assume the next lap stays GREEN; they do not inspect
private event schedules or forecast future traffic wear. Other controllers
retain their existing policies. Pre-race planning remains clean-air.

Run focused verification with:

```bash
python -m unittest tests.test_full_race_background_traffic
```

### Pass eligibility and branch selection (Phase 5.5)

Phase 5.5 calculates passing branches; Phase 5.6 applies isolated successes. Enable the
model on an existing configuration with:

```python
from dataclasses import replace
from full_race.models import PassingMode, PassingParameters

config = replace(config, passing=PassingParameters(
    mode=PassingMode.STOCHASTIC, seed=42,
))
```

Track interactions must also be enabled. Only adjacent starting cars within
`attack_threshold_seconds` (0.5 seconds by default) qualify, on GREEN, with
neither pitting and nonzero passing-opportunity quality. There is no Attack
action. Driver ratings are equal. The time-equivalent score combines relative
clean-air pace, the follower's automatic proximity gain and dirty-air loss,
and one combined track-difficulty cost. Tire wear, compound, warm-up, car pace,
and selected pace mode are already in clean-air timing; background delays and
pit losses are excluded from the passing score.

The normalized difficulty is the mean of circuit difficulty, defending
advantage, and one minus passing-opportunity quality. Its default score weight
is 0.5 seconds. Probability is a logistic mapping with threshold 0 and scale
0.2: scores -0.4, 0, and +0.4 give approximately 12%, 50%, and 88%. These are
synthetic assumptions. DETERMINISTIC mode instead selects Pass only above the
threshold. Default passing mode is DISABLED.

Inspect `lap_result.passing_outcomes` for pair IDs, eligibility/exclusion,
starting gap, score components, probability, mode/seed, draw, and Pass/No Pass.
Sampling uses its own random stream; observing or rejecting an illegal action
consumes no draws. Outcomes stay outside team observations. Isolated successes
now alter lap time, wear, and order as described below.
Phase 5.7 also applies isolated No Pass outcomes. Deferred three-car outcomes
remain diagnostic until 5.8, and can still disagree with timing crossovers. Phase 5.11 will integrate
passing into strategic payoff tables.

```bash
python -m unittest tests.test_full_race_passing
```

### Successful-pass gaps (Phase 5.6)

For one isolated eligible pair, a selected Pass now changes the race. The
configured passing point splits the lap: the attacker follows before passing,
and the former leader follows afterward at the configured exit gap. Segment
times include the selected pace, tire condition, and following effects. The
finishing gap is exit gap plus the new follower's remaining time minus the
new leader's remaining time. No large finishing-gap floor or cooldown is used.
If the new follower catches up again, a small positive minimum (default 0.01
seconds) preserves the selected one-pass branch; next-lap counterattacks remain
allowed. Background delay is counted once and wear is rounded once after
combining both segments. Physical age still advances once.

The later pre-pass arrival anchors pass completion. Logged synchronization
costs reconcile both absolute clocks with the exit gap; they never grant a
catch-up time credit. `passing_timing_adjustment` includes this synchronization
and any minimum-gap clamp. `passing_outcomes[*].successful_timing` records the
segment effects/times, raw/final gap, and wear. The lap's `following_effect`
remains the starting-snapshot estimate; the actual applied totals are in its
timing breakdown and wear increment. Proportional segments and constant
post-pass exposure at the exit gap are synthetic approximations.

Successes apply only when exactly one pair is eligible, the third car starts
outside following range of the pair, and the projected result has no third-car
order conflict. Deferred outcomes carry a reason; isolated No Pass timing is implemented in
5.7, while multi-car resolution awaits 5.8. `apply_successful_passes=False` in
`PassingParameters` retains diagnostic-only behavior for comparison. Default
passing mode remains DISABLED.

Run actual seeded examples with:

```bash
python -m full_race.passing_examples
python -m unittest tests.test_full_race_successful_pass
```

At a 0.20-second clean-air advantage, 50%, 60%, and 90% pass points produce
finishing gaps of 0.360, 0.328, and 0.232 seconds. In the late-pass example,
a subsequent Push-versus-Conserve response can produce a successful counterpass;
no settling period blocks it.

### Failed-pass gaps (Phase 5.7)

Eligible No Pass outcomes now preserve order for isolated pairs. Add the
configured failed-attempt loss (balanced 0.10 seconds) to the follower's
already-calculated lap time. If its projected gap would still be below the
failed-pass minimum (0.15 seconds), add a logged blocking delay to maintain
that separation. The leader's timing is unchanged. Dirty air, proximity gain,
background delay, and tire degradation are already in the baseline times and
are not added again. Existing wear costs remain; no extra failure wear is added.

`passing_outcomes[*].failed_timing` logs projected/raw/final gaps, attempt loss,
and blocking delay. The actual cost is in `passing_timing_adjustment` and
cumulative time. Probability selects No Pass but does not determine its gap.
There is no cooldown; an eligible follower can try again on the next lap.
Outside-range, controlled, pit-participant, and no-opportunity cases receive no
failed-attempt cost. The isolated-pair/third-car guards from 5.6 also apply here.
Set `apply_failed_passes=False` for diagnostic comparison; disable both
application flags to reproduce the 5.5 diagnostic-only behavior.

The examples command above now includes actual seeded failures: projected gaps
0.400, 0.060, and -0.300 seconds finish at 0.500, 0.160, and 0.150 seconds,
respectively. The last case adds 0.350 seconds of blocking delay.

```bash
python -m unittest tests.test_full_race_failed_pass
```

### Three-car battles and defending loss (Phase 5.8)

The default enabled-passing path now resolves the entire field instead of
rejecting close third-car interactions. Adjacent battles have front-to-back
priority. A car participates in at most one battle per lap; overlapping attempts
are marked ALREADY_BATTLED without consuming another draw. A success updates
the order and the post-event neighbor of every affected car. There is no
next-lap cooldown and no additional Attack action.

For a failed battle, both participants pay configurable time losses: balanced
`failed_attack_time_loss=0.10` and `defending_time_loss=0.10` seconds. Thus an
uninvolved Third Car can close on them without an artificial time bonus. The
defending loss applies only to resolved failures, not proximity or successful
passes. No extra battle-wear penalty is added.

All non-pitting cars share the configured passing-point segment boundary.
Following effects and wear are recomputed for the new post-event order, with
total wear rounded once and background delay counted once. Projected catches
without an authorized pass become logged queue delays at the boundary/finish.
Passive separation is 0.01 seconds; a failed pair's minimum finishing gap is
0.15 seconds. A successful pair can be delayed together behind a third car
rather than being allowed a second pass. Pit entrants retain their original
pit transitions and can change classification through the pit cycle.

Inspect `lap_result.interaction_timings` for actual pre/post following context,
total point adjustment, point obstruction, finishing obstruction, and wear.
These time costs appear in `passing_timing_adjustment`. Failed-pass records
also include `defending_loss`; their projected gap includes segment/point-queue
context before the explicit attacker-minus-defender losses, and blocking delay
records the final gap clamp. Diagnostics remain outside team observations.
This is proportional segment physics with constant post-event exposure, not
corner-level simulation.

`resolve_three_car_interactions=False` in `PassingParameters` reproduces the
older isolated 5.6/5.7 execution path for comparison, including its attacker-
only failure cost. The default is true; passing itself remains DISABLED by
default. Earlier isolated-mode tables describe those historical versions.
The current `passing_examples` command uses the new field model.

```bash
python -m full_race.field_examples
python -m unittest tests.test_full_race_field_interactions
```

The failed-battle example shows both fighting cars losing 0.100 seconds,
while Third Car closes from 4.000 to 3.900 seconds behind the leader. Other
examples show a front pass changing Third Car's neighbor and a rear pass
catching First Car without granting a second pass that lap.

### Passing probability logs and replay (Phase 5.9)

The probability formula remains the existing 5.5 logistic mapping. Inspect it
and verify actual executions with:

```bash
python -m full_race.passing_log_examples
python -m unittest tests.test_full_race_passing_report
```

`full_race.passing_report.format_passing_lap(config, lap)` prints score components,
logistic settings, probability, draw, eligibility/exclusion, applied/diagnostic
branch, segment/battle/obstruction losses, actual times/wear, and finishing
order/gaps. Deterministic mode explicitly labels the probability as a logistic
reference: its branch is chosen by a score threshold, not a draw. These are
inspection logs, not additional team observations.

`validate_passing_probabilities(config, lap)` checks the probability and selection
rules without drawing random numbers. `verify_passing_replay(config, entries,
starting_tires, history)` reconstructs a fresh environment and re-executes
recorded joint actions, requiring every lap field to match exactly. Its result
distinguishes partial-prefix verification from a complete race. The source
simulation and random streams are untouched. This in-memory verifier does not
re-run controllers or export a persistent/versioned JSON replay artifact.

The examples include a 35.339% probability with draw 0.236048 selecting Pass,
and an 86.216% probability with draw 0.956034 selecting No Pass. Both two-lap
races replay exactly. A high probability is not a guaranteed pass. Pure weighted
branch evaluation remains in 5.11, separate from deterministic threshold mode;
Monte Carlo distributions remain in Phase 6.

### Synthetic profile validation (Phase 5.10)

```bash
python -m full_race.passing_sensitivity
python -m unittest tests.test_full_race_passing_sensitivity
```

This compares our suggested parameters without retuning them. For identical
tires/Normal pace, a 0.25-second gap and a 0.20-second clean-air advantage,
passing probabilities are 35.3% balanced, 68.9% attacker-friendly, and 19.9%
defender-friendly. One-factor sweeps inspect gap, pace advantage, difficulty,
and logistic scale. Executed timing examples vary the passing point and equal
attacker/defender losses, with matched seeds and exact replay verification.

A 30--50% overall passing-success band is a provisional user design goal for
eligible attempts, not an individual probability limit or a calibrated realism
claim. On an explicitly uniform synthetic grid of three gaps and three pace
advantages, mean probabilities are 37.4%, 66.1%, and 22.9% for the three profiles;
the equal-weight combined mean is 42.1%. These are expected fractions for those
weights, not observed race rates. Different race exposure changes the result.
NOT_ELIGIBLE/ALREADY_BATTLED cases are excluded from the attempt denominator.
The defender-friendly baseline was adjusted to about 20% at the user's request; Phase 6 will evaluate actual rates.

The report highlights model limits: eligibility creates a probability jump
just outside 0.5 seconds, scale moves probabilities toward 50%, and passing
point/battle losses currently affect timing rather than probability. Historical
telemetry fitting remains deferred. The next step is the 5.11 complete
strategic controller, not a new probability formula.

### Independent game-theory team decisions (Phase 5.11)

```bash
python -m full_race.game_team_examples
python -m full_race --three-car-game
python -m unittest tests.test_full_race_game_team
```

`GameTheoryTeamController` is instantiated separately for each team. Every lap,
each team selects the smallest `(expected finishing position, expected total
race time)` cost: position takes priority, time breaks a tie. The environment
receives the selected actions, validates them, resolves physics and chance,
and publishes the resulting next-lap order, gaps, and filtered observations.
It does not choose the teams' actions.

Each team compares enabled pace modes privately against a declared rival-pace
belief (Normal by default), then evaluates legal pit alternatives with visible
sequential commitments and modeled later responses. Unseen earlier commitments
use an independent legal DP-action belief. Modeled rivals cannot see actual
private pace or wear; their decision policy uses public-only state estimates.
Own state/performance are exact for own payoffs; rivals use public stint-based
Normal-wear and neutral-performance estimates. This is a belief-based best
response baseline, not a full Nash-equilibrium claim. Existing independent
race-control-adaptive controllers retain their shortest-time objective.

`JointActionEvaluator` enumerates Pass/No Pass and background traffic outcomes
without random draws or access to live race state. It reuses authoritative
transitions, field physics, and shared SC compression. Expected positions are
weighted across branch classifications, not obtained by sorting expected times.
The forecast uses one current lap, one next-lap traffic-time adjustment, and
existing clean-air/public-belief race-control continuation. Current wear is
included; future traffic wear, repeated future battles, and a full future
race-control position distribution are not rolled out. No private schedule or
future draw is used. Forecast branch records are unsampled predictions, not
actual passing logs.

`team.payoff_history` exposes both stages, own state and rival estimates,
assumed hidden actions, visible commitments, candidates, modeled responses,
branch probabilities and selected action. `format_team_payoffs(team)` prints
the tables. The eight-lap example enables all pace modes, traffic/passing,
and a VSC; three teams finish legally after independently pitting on lap 4,
with gaps 1.333 and 2.219 seconds. The 61-lap CLI scenario retains its original
Normal-only, interaction-disabled configuration. The legacy
`SequentialGameTheoryController` remains available for Phase 3 comparisons.

### Phase 5.12 completion gate

```bash
python -m full_race --validate-phase-5
python -m unittest tests.test_full_race_phase_five_validation
```

The executable gate runs seven complete scenarios, including GREEN, VSC, Safety
Car, hidden/visible commitments, defender-friendly interactions, pace tradeoffs,
and the existing 61-lap default regression. First runs total 97 laps and 582
team decision stages. Each race and payoff history must repeat exactly with
fresh team instances; executed joint actions also undergo independent replay.

Checks cover legal finishes/actions, minimum expected-cost selection, weighted
payoff/probability arithmetic, public-state estimates and commitment visibility,
actual execution, consistent timing/order/gaps, and battle limits. Separate
physics probes check successful/failed passing, natural Third Car gains,
overlapping-attempt suppression, and catching without automatic passing.
Deliberately corrupted evidence is tested to ensure the gate rejects errors.

The report prints scenario counts, action alternatives, chance branches,
selected paces, final order/gaps, and replay verification. The team objective
remains `(expected finishing position, expected total race time)`. This checks
the declared finite-horizon baseline; race distributions and performance
comparisons remain in Phase 6.

## 11. Uncertainty and team knowledge

Pre-race planning uses estimated fixed parameters. The eventual stochastic
environment will hold hidden actual conditions.

Tire degradation parameters should not be resampled independently every lap.
Instead, the environment can sample a coherent hidden tire-set or stint curve,
then add smaller lap-to-lap variation. Track temperature, traffic, pushing,
and damage can modify wear for explicit physical reasons.

This creates a deliberate information boundary:

- The environment knows the sampled true conditions.
- A team begins with pre-race estimates.
- The team observes lap times and public race conditions.
- The team updates its beliefs and replans.

All random processes will use stored seeds so races can be replayed exactly.
Monte Carlo evaluation will compare win rate, finish position, gaps, DNF rate,
variance, action legality, and adaptation quality.

## 12. Independent AI agents

AI agents are the final decision-making layer, not the physics engine. Each
team agent will receive:

- Its own pre-race plan and private history
- Public positions, gaps, tire information, and race-control state
- A validated set of legal actions
- The same environment interface used by baseline controllers

Agents will not see rival private plans or hidden environment parameters. They
must return structured actions, while invalid or late outputs receive a
deterministic fallback. Every observation, response, explanation, validated
action, and outcome will be logged for course-project evaluation.

## Development phases

| Phase | Purpose | Status |
| --- | --- | --- |
| 1 | Deterministic single-car DP planner | Complete (Steps 1.1-1.10) |
| 2 | Deterministic execution environment | Steps 2.1-2.6 complete |
| 3 | Three cars and non-LLM controllers | Planned |
| 4 | VSC and Safety Car states | Planned |
| 5 | Traffic and overtaking | Planned |
| 6 | Seeded stochastic evaluation | Planned |
| 7 | Independent AI team agents | Planned |
| 8 | Weather and optional extensions | Planned |

The detailed incremental checklist is in `NEXT_STEPS.md`.

Phase 2.3 verifies uninterrupted repeated pit stops. Bellman-generated
two-stop plans using all three compounds execute with identical environment
states and predicted times. The environment also supports a three-stop race
when supplied with a fourth physical tire set, while the standard planner
continues to use one new set per dry compound.

Phase 2.5 separates physical tire age from effective wear and makes Conserve,
Normal, and Push configurable driver modes. Bellman can optimize the mode and
pit decision together when all modes are enabled. Normal-only configurations
preserve every earlier result, including the historical Singapore scenario.

Phase 2.6 provides two deliberately different rankings. Family-constrained
Bellman optimization returns only the fastest exact plan from each compound
family, giving a strategically diverse Plan A/B/C list. The exact K-best
solver preserves different pit laps, physical tire sets, and driver-mode
sequences for timing sensitivity. Both use the same plan builder and
environment execution checks.

Run the best plan from each of the five fastest distinct families with:

```bash
python3 -m full_race --scenario singapore-2019-full-race --top-k 5
```

Request the mathematically fastest exact paths, including similar strategies
from one family, with:

```bash
python3 -m full_race --scenario singapore-2019-full-race --top-k-exact 5
```

## Current source layout

| Location | Responsibility |
| --- | --- |
| `full_race/models.py`, `physics.py`, `transitions.py`, `terminal.py` | Race data, lap physics, and state changes |
| `full_race/solver.py`, `optimizer.py`, `plan.py`, `validation.py` | Bellman optimization, plan recovery, and independent validation |
| `full_race/environment.py`, `controllers.py`, `plan_execution.py` | Race execution, controller decisions, and plan checks |
| `full_race/scenarios.py`, `__main__.py` | Historical inputs and the `python3 -m full_race` runner |
| `tests/` | Unit, integration, historical-scenario, and exhaustive-search tests |
| `NEXT_STEPS.md` | Detailed implementation roadmap |
| `models.py`, `physics.py`, `solver.py` | Original two-car pit-window prototype |
| `scenarios.py`, `main.py` | Prototype scenarios and command-line runner |

## Current intentional simplifications

- One shared deterministic fuel effect; teams do not choose fuel loads.
- Discrete warm-up penalties rather than continuous tire temperature.
- Historical baseline configurations enable Normal driving only; synthetic
  experiments can enable Conserve and Push.
- Neutral car pace, degradation, and warm-up modifiers for every car.
- Exactly one available new Soft, Medium, and Hard set in the Phase 1
  starting optimizer.
- Green-flag single-car optimization before traffic and race control.
- No consecutive same-compound dry stints.
- No random degradation in the deterministic planner.
- Three conditional starting-compound optima, but not yet the global best `K`
  exact strategy paths.

These are staged modeling decisions, not claims about real F1 behavior.

## Original pit-window prototype

The repository still includes the original two-car sequential game. At each
lap, the first car acts and the second car observes and responds using actions
`Stay Out`, `Pit Medium`, or `Pit Hard`. Each matrix cell contains a predicted
finish-line gap rather than an immediate lap gain.

The `singapore-2019` preset starts at lap 19 with Charles Leclerc first and
Sebastian Vettel second. It was used to develop compound-specific undercut,
overcut, and backward-induction logic. It remains a useful prototype, but it
does not yet use the new full-race Bellman planner.

Run it with:

```bash
python3 main.py --scenario singapore-2019
```

List prototype scenarios and options with:

```bash
python3 main.py --list-scenarios
python3 main.py --help
```

## Tests

Phase 7.1 includes a free offline agent foundation using the existing
`pi_agent` environment. Three neutral mock teams use strict JSON starting-tire,
private-pace and visible-pit messages, private bounded recent history, legal
planner fallback, time/size/call limits and the current 2-second visibility rule.
No API transport is implemented; paid or unknown transports are blocked.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_smoke
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m unittest discover -s tests
/Users/emilysmart/miniforge3/envs/pi_agent/bin/node scripts/pi_preflight.mjs
```

The Python smoke runs valid and fault-injected six-lap races, blocks socket
connections, checks legal finishes and exact/fresh-controller replay, and saves
[offline evidence](reports/phase7_1/smoke_report.json). The Node command above
checks installed Pi sessions offline; neither command makes paid model calls.
Before any future paid task, provide a call/cost estimate and spending limits
and obtain fresh explicit user permission. Approval of code or earlier calls
does not approve a new paid run. The historical `--live` preflight option must
not be run without that permission.

Team personalities and private pre-race plans are implemented in Phase 7.3 below.
Compact strategy memory is implemented in Phase 7.4 below; unsolved payoff-table
assistance is implemented in Phase 7.5 below in [the roadmap](NEXT_STEPS.md). These are not part
of the neutral Phase 7.1 smoke. Phase 7.2 includes the offline Pi SDK bridge
and contract below; live-provider execution and broader model-behavior tests
remain future work.

Run the Phase 7.2 Python → installed Pi SDK → fake-provider smoke:

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.pi_bridge_smoke
```

The [versioned schema](schemas/pi_agent_v1.json) defines START/PACE/PIT requests
and responses, including reserved future context fields. The bridge gives each
team its own worker and creates a fresh tool-free Pi conversation per call.
It loads no real credentials, blocks networking, kills timed-out workers, and
checks identity/size/stage boundaries. A paid backend cannot be selected.
The [offline report](reports/phase7_2/smoke_report.json) and example requests
include valid and fault-injected legal races with exact/fresh-controller replay.
The [example spending manifest](reports/phase7_2/spending_manifest_example.json)
is a cost preview, not authorization: it is explicitly awaiting user permission
and live dispatch is disabled. Future live runs require a fresh estimate,
explicit user approval and separately enabled budget-enforced execution.

Phase 7.3 adds optional `AgentConfig(pre_race_planning=True, profile='redbull')`
with `redbull`, `mercedes`, `ferrari` and neutral control profiles. These are
fictional competent preferences, not historical claims or forced actions.
The [v2 contract](schemas/pi_agent_v2.json) requires a private starting plan:
tyre sequence, pit windows, pace approach and SC/VSC/traffic contingencies.
Inventory, ownership, compound/stop rules, windows and legal finish feasibility
are validated atomically with starting tyre; invalid plans use a legal fallback.
Plans are advisory, privately stored and included in each team's later context.
No opponent plan, solved equilibrium or recommended plan is sent to a team.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_planning_smoke
```

The [offline planning smoke](reports/phase7_3/smoke_report.json) uses the actual
Pi SDK with a fake provider for valid/invalid-plan races, exact replay and fresh
controller replay. It costs $0 in API usage. START output allowance is 1,024;
lap responses remain 256 by default. Any future paid estimate must include both
limits and obtain fresh user permission. Identical fake plans are valid and do
not establish live personality effects. Compact memory is implemented below;
payoff-table assistance is implemented in Phase 7.5 below.

Phase 7.4 enables optional bounded private notes with
`AgentConfig(pre_race_planning=True, memory_enabled=True)`. The
[v3 contract](schemas/pi_agent_v3.json) adds optional replacement `memory_update`
fields to existing responses, without another model call. Notes contain only
intention, uncertainties, lessons and reconsideration conditions, bound to their
owner and capped at 1,536 bytes. They cannot overwrite race facts or private
plans. Fresh context includes current own/public observations, the private plan,
one memory snapshot and two recent own actions; full histories remain local.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_memory_smoke
```

The [offline memory report](reports/phase7_4/smoke_report.json) verifies legal
finishes, action/fresh-controller replay and reloaded memory transitions through
the real Pi SDK/fake provider. Bad memory retains the valid action and old notes;
bad overall responses/actions or timeouts retain notes and use action fallback.
Race reset clears notes/revisions, and no opponent memory enters a request.
START output cap stays 1,024; memory-enabled lap calls use 768. Future paid
estimates must account for these changed caps and require fresh user permission.
No paid backend is enabled; these tests use zero API calls and cost $0.

Phase 7.5 optionally enables `AgentConfig(pre_race_planning=True,
memory_enabled=True, payoff_assistance=True)`. The [v4 contract](schemas/pi_agent_v4.json)
adds unsolved numerical tables built independently for each team from its own
exact state and public rival estimates. PACE varies own pace; PIT fixes it and
conditions only on visible commitments. Rivals are assumed Normal now. All
applicable current legal combinations are shown in action-based order, with
terminal-infeasible combinations explicitly marked and null-valued. Forecasts
are approximate; no best response, equilibrium or recommendation is supplied.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_payoff_smoke
```

The [offline payoff smoke](reports/phase7_5/smoke_report.json) uses real Pi SDK
sessions with a fake provider, zero network/API calls and $0 cost. It compares
assistance on/off and a tiny table budget with legal/fresh-controller/action
replay. Every included table retains all applicable Cartesian combinations.
If a table or total prompt exceeds its budget, omit the entire table, log the
reason and ask for an action without forecasts; never silently drop rows.
Defaults: table 12,000 bytes; whole request 16,000 bytes. The smoke explicitly
allows 24,000/32,000 and reports actual sizes. Future paid estimates must use
the larger measured inputs and obtain fresh user permission; live execution
remains disabled. Separate matchup/model-effect comparisons belong to 7.6.

Starting tyres now depend on controller policy in batch races:

- Fixed: fastest nominal full-race starting plan.
- Reactive: uniformly sample starts within 2 seconds of the fastest plan;
  `BatchExperiment.reactive_start_tolerance` can be set to 5 or another
  nonnegative threshold. The selected plan also supplies its pit windows.
- Game: evaluate all 27 simultaneous starting profiles with current public grid,
  nominal cars and Normal opening pace. Check all unilateral deviations for
  pure Nash equilibria. Select among equilibria using a common public
  lexicographic convention; if none exists, explicitly report a minimum-regret
  fallback (not a Nash or mixed equilibrium). Rival controller types and actual
  starting draws are not supplied. One joint opening lap is followed by the
  existing approximate continuation, not a full future battle rollout.

Run matched mixed-controller and all-game 61-lap examples:

```bash
/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.starting_strategy_examples
```

The [starting-strategy results](reports/starting_strategy/summary.md) include
seeds 42/43 under stochastic and scripted multiple-event control, full lap logs,
replayable evidence, 27-row starting tables and random-choice seed metadata.
Original tyre parameters remain unchanged; the current starting game still
selects Hard for every game car. Earlier Phase 6.6 reports preserve their
original shared-start methodology and are not regenerated by this command.

For a comparison with all six mixed-controller grid rotations on the same
seeds and scenarios, run:

```bash
/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.rotated_starting_examples
```

This runs 24 full-distance races (seeds 42/43, stochastic and scripted multiple
events) and writes [grid-position averages](reports/rotated_starting_strategy/summary.md).
Each strategy/grid cell contains eight observations. Both controller assignment
and starting policy vary as intended; car identities and environment seeds stay
fixed. All six rotations are checked for matching race-control timelines, and
saved race evidence is reloaded, audited and action-replayed. These are two
seed groups per scenario, not eight independent seeds per cell.

Repeat the original 12-seed stochastic-only comparison under the current
starting policies (72 races, 24 observations per strategy/grid cell):

```bash
/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.rotated_starting_examples --stochastic-only --seeds 12 --output reports/starting_strategy_seeds_0_11
```

This uses random Markov SC/VSC, with no scripted events. Results are saved
separately from both the original Phase 6.6 evidence and the seeds 42/43 examples.

The separate `baseline` controller starts with the fastest fixed plan. Its
fallback payoff retains that plan's remaining pace/pit schedule, evaluated from
actual own wear under the same public control beliefs and current joint physics
as candidate actions. Deviations require more than 0.05 expected-position gain,
or more than 0.5 seconds with tied expected position. After an executed deviation
it rebuilds a legal deterministic remaining reference plan from the next actual
state. It retains the existing Normal rival-pace belief and approximate future
interaction model; these thresholds do not guarantee actual improvement.

```bash
/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.rotated_starting_examples --baseline --stochastic-only --seeds 12 --output reports/baseline_adaptive_seeds_0_11
```

The output includes per-race follow/deviation counts, readable per-lap decision
tables, and `adaptation_decisions.json` with both PACE and PIT costs, original
fixed-plan comparisons, visible commitments and hidden-action assumptions.
The original `game` controller is preserved.

Pit decisions obey the configured reaction-time visibility threshold (default
2 seconds): gaps below the threshold hide the earlier car's current decision;
gaps at or above it reveal the pit/stay and destination compound. This is
pairwise visibility, not transitive grouping of a whole close pack. All pace
decisions are private and simultaneous. The sequential hidden-information
response model is not a solved simultaneous Nash equilibrium for close cars.

The original 1-second race evidence is retained. Repeat either matchup with an
explicit threshold using `--reaction-time 1`, `--reaction-time 2`, or
`--reaction-time 3` and a separate output directory. The seed 0–11, 2-second
reruns are saved under `reports/baseline_adaptive_reaction_2s` and
`reports/game_reaction_2s`. Run
`/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.reaction_comparison`
to compare them against the saved 1-second runs and verify that only the
reaction threshold differs in configuration, with matched starts and event
timelines. See [paired comparison](reports/reaction_comparison/summary.md).

Inspect the three-car joint pit/tyre payoff tables and response paths with:

```bash
/Users/emilysmart/miniforge3/envs/research/bin/python -B -m full_race.joint_payoff_report
```

This opt-in diagnostic runs a 61-lap mixed-controller race and writes reports
for laps 1, 32 and 35 under [reports/joint_payoff](reports/joint_payoff).
Each report includes all legal joint pit choices for each own pace, all cars'
costs, predicted response paths, visible commitments and the selected action.
Rival pace remains a Normal belief. PACE-stage pit choices are provisional;
PIT-stage rows use actual visible commitments. Public-belief response nodes
are distinguished from the team's own-information payoff table.
The reporting subclass leaves the production controller unchanged.

Run the complete test suite with:

```bash
python3 -m unittest -v
```

The tests cover the original two-car game and the new full-race models,
physics, transitions, terminal rules, and Bellman solver.

### Phase 7.6 comparisons and live Pi pilot

The free pipeline checks can be repeated without paid API calls:

```sh
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_comparison
```

They use the actual Pi SDK with a fake provider and block network calls:
107 six-lap checks and seven 61-lap feasibility races (114 races, 1,069 laps).
See the [offline report](reports/phase7_6/summary.md).

The separately authorized live pilot completed 12 × 61-lap Pi/game/fixed races,
seed 0, all six grid rotations with payoff tables off/on. Its 1,476 GPT-6-luna
calls took 26.4 minutes and recorded **$0.3193875** in token charges. All replay
checks passed; 455 regression tests pass. Game theory won all races, fixed was
second and Pi third; Pi's mean gap was 124.922 s unassisted versus 81.470 s assisted.
One JSON failure used a legal fallback, without a paid retry. These are exploratory
one-seed results for the current prompt/memory/controller pipeline.

See the [live report](reports/phase7_6_live/summary.md),
[completion and cost reconciliation](reports/phase7_6_live/completion.json),
[spending ledger](reports/phase7_6_live/budget.json), and
[run manifest](reports/phase7_6_live/manifest.json).

`full_race/pi_live.py` reserves a conservative maximum cost before each request,
reconciles provider token usage and stops on uncertain charges. The approved
notification/stop limits were $2/$4; neither was reached. No tools, compaction,
paid retries, installations or environment writes were used. **New paid tasks
require fresh explicit permission.** The stored controller kind `pi_fake` is
legacy; transport metadata (`backend: live`) identifies actual paid calls.
Broader live lineups and seeds remain separate future experiments.

### Phase 7.7 free seed-0 performance and behavior audit

```sh
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_behavior_analysis
```

This reads the existing live evidence, blocks network/subprocess dispatch, and
writes the [analysis report](reports/phase7_7/summary.md). No API calls or new
races are needed. Tables keep assistance conditions separate and report each
strategy from P1/P2/P3 and overall, with two starts per grid slot. The report
also reconciles time components, audits payoff/explanation consistency,
visibility, memory and latency, and provides all 12 lap-by-lap race reviews.

The results diagnose the current controller setup rather than establish
population-level superiority. Seed0 has VSC but no SC, and DNF is disabled.
No controller fixes or further paid runs are included; final seed count and
experiment scope remain pending review. See [completion](reports/phase7_7/completion.json).

### Offline public-model and pit-justification revision

Enable `AgentConfig(informed_context=True)` for the revised v5 interface. Every
request includes the public physics equations/parameters and factual own stop
progress. Pitting requires a bounded four-field decision justification; staying
omits it. No fixed-plan solution or private rival information is supplied.
Legacy requests remain replayable.

```sh
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_context_revision
```

This command is free: it upgrades historical payloads for an estimate and runs
fake-provider SDK smoke/replay checks. All473 regression tests pass. See the
[revision report](reports/phase7_7_context_revision/summary.md).
The same12-race seed0 live rerun is estimated at **$0.49–$0.71**, with a suggested
$1 budget. No rerun was authorized or executed. New live work needs a fresh
approval and spending configuration; the old pilot authorization is closed.

### Revised v5 seed-0 live results

The approved rerun is complete:12races×61laps,1,476calls,26.8minutes,
**$0.528924** in recorded API charges, within its$1ceiling. No paid calls remain.
See [results](reports/phase7_7_context_revision_live/summary.md) and
[completion](reports/phase7_7_context_revision_live/completion.json).

Pi mean gap was58.075s without tables versus124.922s originally, and27.599s
with tables versus81.470s originally. Assisted Pi won1/6races, overall mean
finish2.667; unassisted remained third in all6. Separate condition/grid tables
are included. There were52fallbacks,19changing model-proposed actions, so these
are Pi-plus-fallback results from one seed.474tests and all replays pass.

To regenerate the report without model calls:

```sh
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_revision_report
```

Original artifacts are preserved. Earlier cost/authorization estimates are
historical snapshots. Future paid experiments require fresh permission.

### Local response repair and one correction

`AgentConfig(response_recovery=True,max_correction_attempts=1)` keeps a legal
action when only its explanation is too long, truncates/logs the explanation,
and recovers a single unambiguous JSON object from prose. Invalid actions or
required justifications can get one correction using unchanged race information.
No transport/timeout retries; a failed correction uses the legal fallback.
Both attempts are logged and replayable. Historical strict behavior is preserved
when the option is disabled.

Paid correction calls remain disabled for both completed authorizations. A new
paid run/correction budget requires fresh permission. This change ran no Pi or
SDK sessions:84Python-only tests passed with network/subprocesses blocked.

```sh
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_recovery_audit
```

This command only classifies saved responses.50of52latest-pilot fallback
responses are locally repairable;2remain ambiguous. Existing race outcomes are
unchanged. See the [report](reports/response_recovery/summary.md).
