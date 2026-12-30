# Next Steps: Expanding the F1 Strategy Simulator

## Deadline baseline: previous v5 prompt restored (December 4, 2026)

Use `baseline_agent_settings()` from `full_race.agent_baseline` for future
informed-Pi jobs. It restores pre-guidance instructions while retaining payoff
tables/public tyre physics and free local response repair; no paid corrections.
46 focused tests and offline prompt comparisons pass. No live calls were made.
See `reports/previous_prompt_restored/summary.md`. The six completed historical
assisted seed0 rotations are already available for deadline analysis; disclose
their34 format fallbacks and keep the newer explicit-reading condition separate.
Do not restart the stopped paid batch or mix prompts within its checkpoints.

## Provider recovery safeguards (implemented offline, December 2, 2026)

Future live runners now checkpoint every agent request/response/validated action
and memory, plus environment/RNG state at decision and lap boundaries. Resume
uses verified local response replay, preserving the existing cumulative budget.
Structured HTTP/stream diagnostics and bounded selective retry support are in
place; paid retries default to zero and need explicit authorization. Policy,
authentication, invalid and unknown errors stop. Offline recovery tests pass.
See `reports/provider_recovery/summary.md` for usage and limitations. The stopped
PIT26 race has not resumed; the next live step requires a separate estimate and
approval for a small diagnostic. No paid calls were made for this implementation.

## Reaction threshold: 2 seconds (current default)

Changed both the model and game-example defaults from 1 to 2 seconds. Gaps
below 2 seconds hide prior pit commitments; gaps at/above 2 reveal them.
Visibility remains pairwise and all pace decisions remain private. Explicit
thresholds remain configurable through `--reaction-time`, including 1 and 3.
400 tests pass, including exact 2/3-second boundary and default tests.

Repeated both original-game/fixed/reactive and baseline-adaptive/fixed/reactive
on seeds 0–11, stochastic-only, all six rotations: 144 new 61-lap races. Both
saved batches passed audits, reload and action replay. Grid averages and
overall means are unchanged from their 1-second counterparts: original game
2.153 overall; baseline-adaptive 1.736 overall. These are separate matchups.
Paired evidence audits confirm the threshold is the only configuration change,
all starts and event timelines match, and no executed car-lap action changed
in either experiment. More restrictive visibility did not change selected
actions on these seeds; it is not evidence of general threshold insensitivity.
See [paired threshold comparison](reports/reaction_comparison/summary.md),
[baseline 2-second results](reports/baseline_adaptive_reaction_2s/summary.md),
and [original-game 2-second results](reports/game_reaction_2s/summary.md).
Prior sections and archived evidence describing a 1-second default are
historical; their saved configuration values remain intact.

## Baseline-adaptive experiment

Implemented a separate fixed-plan improvement-gated strategy, preserving the
existing game controller. It starts with fastest nominal plan, compares a
retained scheduled continuation against game-evaluated alternatives, and
requires >0.05 expected-position improvement or >0.5 seconds when position is
tied. After a deviation it rebuilds a legal remaining reference from the next
observed state. Existing private pace and pairwise pit visibility rules remain.

Seeds 0–11, stochastic-only, six rotations: 72 full 61-lap races audited and
replayed. Mean grid P1/P2/P3 positions: baseline-adaptive
1.375/1.750/2.083 (overall 1.736); fixed 1.792/2.250/2.458 (2.167);
reactive 1.667/2.042/2.583 (2.097). It follows the rolling reference on
4,208/4,392 laps (95.8%), deviates on 184 (2.56/race; range 0–7), and
differs from the original fixed schedule on 710 laps. These are distinct
quantities because the reference is updated after deviations.
See [results and per-race counts](reports/baseline_adaptive_seeds_0_11/summary.md).
Each race also has a Markdown decision trace and raw PACE/PIT payoff/visibility
logs. Both stages' costs are shown: PIT-stage costs condition on pace already
committed, so equal PIT costs do not imply an earlier pace deviation lacked a
predicted gain. This is exploratory evidence under the existing approximate
payoff model, not a universal strategy guarantee. 398 tests passed.

## Starting-policy follow-up (2026-11-23)

Latest matched rerun: seeds 0–11, stochastic Markov control only (no scripted
SC/VSC), all six rotations, 72 × 61-lap races. Current starting policies,
unchanged tyres, reactive threshold 2 s. Each strategy/grid cell has 24
observations from 12 seed groups. Mean positions from P1/P2/P3: game
2.208/2.000/2.250 (overall 2.153), fixed 1.625/2.000/2.167 (1.931),
reactive 1.708/1.875/2.167 (1.917). Thus game still underperforms in the
original seed sample despite doing well in the seeds 42/43 demonstrations.
All 72 saved races passed reload/audit/action replay and matched race-control
timeline checks. See [report](reports/starting_strategy_seeds_0_11/summary.md).
Reproduce via `full_race.rotated_starting_examples --stochastic-only --seeds 12
--output reports/starting_strategy_seeds_0_11` using research Python.

The subsequent fair mixed-controller comparison runs all six assignments for
each seed 42/43 under stochastic and multiple-event control: 24 races, 61 laps
each, eight observations per strategy/grid cell. All saved races were reloaded,
audited and replayed; event timelines match across rotations of each seed.
See [rotated grid statistics](reports/rotated_starting_strategy/summary.md).
Combined mean positions from starting P1/P2/P3: game 1.125/1.125/1.250;
fixed 2.000/2.250/2.750; reactive 2.250/2.500/2.750. These exploratory
two-seed results supersede the unrotated examples for mixed-strategy
comparisons, not for broad statistical claims. The original tyre curves remain.

Implemented independent starting policies: fixed uses fastest nominal plan;
reactive samples uniformly within a configurable 2-second default race-time
window; game evaluates the 27 simultaneous starting profiles and checks pure
Nash equilibria. Actual starts remain private until all teams commit. The
starting-game payoff uses public grid, nominal cars, Normal opening pace, one
joint opening lap and existing continuation. It does not roll out all future
multi-car battles. If no pure equilibrium exists, the reported minimum-regret
fallback is explicitly not an equilibrium. A public tie convention selects
among multiple equilibria. Opponent controller types are not revealed.

Eight audited/replayed 61-lap examples compare game/fixed/reactive against
game/game/game, seeds 42/43, stochastic and scripted multiple-event races.
See [results](reports/starting_strategy/summary.md). With unchanged tyre curves,
Hard/Hard/Hard is still the game equilibrium; reactive chooses Hard at seed 42
and Medium at seed 43. All-game winner margins are about 1.9–2.5 seconds in
these examples, versus 3.7–21.7 seconds for mixed-controller races. This small
illustrative sample is not evidence of universal superiority or more overtakes.
The earlier Phase 6.6 shared-start reports are historical evidence of the
previous policy, not results of this new starting rule.

Next useful investigation: test the candidate tyre profile separately and
assess a longer opening interaction horizon before claiming strategic starting
diversity or realistic starting-compound calibration.

## Current model

The current simulator studies one final pit window between two cars. The first
car acts first because it reaches pit entry first; the second car observes that
choice and responds. Both cars start the Singapore scenario on Soft tires and
can stay out, pit for Medium, or pit for Hard.

The next goal is to evolve this into a full-race strategy model that can plan
before the race and continuously revise the plan as the race develops.

## Course-project direction

The final project will be a multi-agent Formula 1 race strategy simulator with
three teams initially and an optional fourth team later. Each team controls one
car. The race environment owns the physics and random events; team controllers
only choose legal strategic actions.

The final research question is:

> How effectively can independent strategy agents adapt their pre-race plans
> to tire degradation, competitor stops, traffic, Safety Cars, and unexpected
> race events?

The project should be built from the environment outward. An LLM should not be
introduced until the physics, transitions, legal actions, and non-LLM strategy
baselines are correct. Otherwise, unexpected results cannot be attributed
cleanly to either agent reasoning or simulator behavior.

The development progression is:

```text
Deterministic single-car dynamic-programming planner
                         |
                         v
Validated multi-stop race environment
                         |
                         v
Three-car environment with rule-based controllers
                         |
                         v
Sequential game-theory controller
                         |
                         v
VSC, Safety Car, traffic, passing, and uncertainty
                         |
                         v
Independent AI team agents using the same action interface
```

## Target architecture

```text
Pre-race inputs and tire inventory
                 |
                 v
      Full-race strategy planner
                 |
                 v
        Planned compound sequence
          and flexible pit windows
                 |
                 v
          Live race-state updates
                 |
                 v
 Rule-based or game-theory optimization each lap
                 |
                 v
 Revised stops, compounds, and race outcome
```

The pre-race plan is a baseline, not a commitment. The live solver should
recalculate after tire behavior, traffic, weather, or race-control conditions
depart from the original assumptions.

## Environment and controller boundary

The environment is authoritative. It calculates:

- lap times and fuel effects;
- tire degradation and warm-up;
- positions, gaps, pit loss, and traffic;
- legal tire use and remaining tire sets;
- VSC and Safety Car transitions;
- passing, crashes, retirements, and final classification.

A team controller cannot change those results directly. It receives an
observation and returns an action. This interface should remain the same for a
fixed plan, rule-based logic, game theory, or an LLM:

```text
observation -> team controller -> validated action -> environment transition
```

This separation lets the project compare different decision makers fairly.

## Initial dynamic-programming planner

The first implementation milestone is a deterministic, single-car,
green-flag planner. It should answer:

> Starting before lap 1, what legal starting tire, number of stops, compound
> sequence, and set of pit laps minimizes total race time?

### Planner state

A memoized state should contain only information that changes the optimal
future:

```text
current lap
current compound
current tire age
remaining tire-set inventory
compounds already used
completed stops
current warm-up profile step
```

Elapsed race time is not part of the state. The dynamic program returns the
minimum remaining time from that state.

### Planner actions

```text
Stay Out
Pit Soft, if a legal set is available
Pit Medium, if a legal set is available
Pit Hard, if a legal set is available
```

The starting compound is evaluated before lap 1 by creating one initial state
for every legal starting set.

### Transition convention

If a car pits at the end of lap `L`:

1. It completes lap `L` on its current tire.
2. Pit-lane loss is added.
3. The selected tire set is consumed.
4. Lap `L + 1` begins on the new compound at age zero.
5. The new compound's discrete warm-up profile begins on the out-lap.

This convention should replace the simplified one-window assumption that
assigns the pit lap to the new compound.

### Bellman recurrence

Let `V(state)` be the minimum time required to finish:

```text
V(state) = min over legal actions(
    immediate lap and pit cost
    + V(next_state)
)
```

At the finish, return zero for a legal strategy and infinity for a strategy
that violates compound-use or tire-inventory rules. Cache each state so the
same future is not recomputed through multiple strategy paths.

The planner should store both the best value and action so it can reconstruct:

- starting compound;
- number of stops;
- pit laps;
- compound sequence;
- stint lengths;
- total predicted race time.

After the best plan is correct, retain the best several exact action paths and
calculate isolated pace-based pit windows using time-loss tolerances rather
than arbitrary lap ranges. Do not treat nearby pit laps as tactically
equivalent: once rivals exist, an earlier stop may be an undercut while a later
stop with the same compound sequence may be an overcut.

### Planner validation

Begin with races of approximately five laps where every legal strategy can be
enumerated. Compare dynamic-programming results against exhaustive search and
hand-calculated results. Tests must cover tire aging, warm-up, set consumption,
compound rules, maximum stops, starting-tire choice, and strategy recovery.

## 1. Full-race and multiple-stop strategy

The simulation should no longer end when either car makes one stop. A stop
should update the car's state and the race should continue.

The expanded state should include:

- current lap and laps remaining;
- cumulative race time and track position for each car;
- current compound and tire age;
- tire-set inventory, including new and used sets;
- compounds already used;
- completed pit stops;
- shared lap-dependent fuel effect;
- current race-control state;
- gaps to relevant traffic groups.

The action list remains dynamic:

```text
Stay Out
Pit Soft, if legal and available
Pit Medium, if legal and available
Pit Hard, if legal and available
```

After resolving the two cars' sequential decisions, the model advances to the
next lap and permits additional stops later. This allows it to compare one-,
two-, and three-stop plans rather than assuming one final stop.

## 2. Starting-tire selection

For a pre-race simulation, the starting compound should normally be a model
decision. Before lap 1, the planner evaluates every legal and available
starting compound:

```text
Start Soft
Start Medium
Start Hard
```

For each starting tire, it searches the best complete strategy:

```text
Start compound
    + number of stops
    + later compounds
    + pit laps
    = total expected race result
```

The model then selects the starting tire with the best objective value. That
objective can be minimum expected race time, maximum win probability, or a
risk-adjusted combination.

Starting-tire choice must respect the regulations and scenario being modeled.
If a historical race or a particular ruleset fixes the starting tire, the
starting compound is an input rather than an action. Once the race begins, the
chosen starting tire becomes part of the observed state and can no longer be
changed retrospectively.

The planner should report more than one exact plan:

- recommended starting compound;
- expected number of stops;
- compound sequence;
- preferred pit windows;
- best alternative plan;
- sensitivity to degradation, traffic, and Safety Car assumptions.

## 3. Tire inventory and legality

Each physical tire set should track:

- compound;
- new or used status;
- initial tire age;
- availability;
- whether it has already been used.

The action generator should only offer available sets and should enforce the
applicable dry- and wet-race compound rules. Regulations should be configurable
by season rather than permanently embedded in the solver.

## 4. Pre-race optimization

The planner should enumerate or optimize legal strategy families such as:

```text
Medium -> Hard
Soft -> Hard
Soft -> Medium -> Hard
Medium -> Hard -> Soft
```

For every family, it searches feasible pit laps and calculates the race to the
finish. Dynamic programming should reuse repeated future states rather than
naively simulating every full decision sequence.

The pre-race output should use isolated pace-based pit windows where possible:

```text
Primary plan: Medium -> Hard
Target stop: laps 23-27

Alternative: Medium -> Hard -> Soft
Target stops: laps 18-21 and 43-47
```

These windows describe similar single-car race times, not identical tactics.
Every candidate retains its exact pit laps. Undercut, cover, and overcut are
relative to a specific rival's stop and therefore are classified only by the
multi-car live strategy layer.

## 5. Live rolling-horizon optimization

During the race, the state should be updated with observations:

- actual gaps and positions;
- measured lap pace;
- observed degradation;
- tire compounds used by competitors;
- traffic around the pit exit;
- weather and track evolution;
- VSC or Safety Car status.

The solver then recalculates the best remaining strategy each lap. It can keep
the pre-race plan, move within the planned window, or switch to a different
number of stops.

## 6. Fuel-load and car/driver pace

Full-race simulation requires lap pace to change as fuel burns off:

```text
lap_time = track_base
           + fuel_effect
           + car_pace_offset
           + driver_pace_offset
           + tire_effect
           + traffic_effect
```

Fuel correction is necessary when estimating degradation from historical lap
times. Otherwise, a lighter car can conceal worsening tire performance.

Separate pace offsets also allow the gap to evolve naturally when both cars
use equivalent tires.

### Physical tire age and effective tire wear

The environment should keep two separate tire measurements:

```text
physical_tire_age: integer laps completed on the set
effective_tire_wear: normal-lap-equivalent wear accumulated on the set
```

Physical age always increases by exactly one after a completed racing lap. It
is used for stint reporting, rules, and warm-up progression. Degradation uses
effective wear instead:

```text
degradation = alpha * effective_tire_wear
              + beta * effective_tire_wear ** 2
```

Each driver pace mode has an immediate lap-time adjustment and a wear
increment. Initial transparent values can be calibrated later:

| Pace mode | Immediate pace adjustment | Wear added after the lap |
| --- | ---: | ---: |
| Conserve | +0.40 s | 0.80 |
| Normal | 0.00 s | 1.00 |
| Push | -0.50 s | 1.50 |

The lap is timed using wear at the start of that lap plus the pace-mode
adjustment. The environment then adds the selected mode's wear increment for
future laps. This means pushing provides speed now but increases later
degradation. Temperature, dirty air, lockups, and tire damage may later modify
the wear increment for physical reasons.

Phase 1 intentionally assumes `Normal` mode on every lap, so effective wear
equals physical tire age and the current deterministic planner does not need a
larger state. The separate wear field is introduced in the lap-by-lap
environment, where push and conserve decisions become available.

## 7. Overtaking and defensive ability

The current model equates lower cumulative time with finishing ahead. A larger
model must distinguish catching a car from passing it.

### First implementation: deterministic passing cost

When the second car closes within a configurable following threshold, apply a
dirty-air penalty. To complete a pass, it must accumulate a sufficient pace
advantage to pay an overtaking cost:

```text
effective_attack = raw_pace_advantage
                   + DRS_bonus
                   + attacker_ability
                   - defender_ability
                   - track_overtaking_difficulty
```

If `effective_attack` exceeds a passing threshold, positions swap. Otherwise,
the attacking car remains behind and loses time in dirty air.

This version is deterministic, easy to inspect, and suitable for testing the
state transitions.

### Later implementation: probabilistic passing

Each close-following lap can instead produce a pass probability:

```text
P(pass) = logistic(
    pace advantage
    + tire advantage
    + DRS availability
    + attacker rating
    - defender rating
    - circuit difficulty
)
```

The relevant terms are:

- **attacker ability:** braking, racecraft, and willingness to attempt a pass;
- **defender ability:** positioning and ability to delay a faster car;
- **pace advantage:** expected clean-air lap-time difference;
- **tire advantage:** compound and tire-age difference;
- **DRS effect:** track- and zone-specific assistance;
- **circuit difficulty:** how hard passing is at the venue;
- **dirty-air penalty:** time lost while following without completing a pass.

A successful pass swaps track positions and updates the time gap. A failed
attempt may add a small time or tire cost. Ratings should initially be modest,
transparent offsets and later be fitted from historical close-following and
passing data.

Overtaking should not be represented by simply making one driver's normal lap
time permanently faster. It only matters when cars are close enough to
interact, and its effect depends on both attacker and defender.

## 8. Traffic and pit-exit position

A scalar traffic penalty should eventually be replaced with a simplified race
field or traffic groups. For each proposed stop, calculate:

- expected pit-exit position;
- cars immediately ahead and behind;
- their expected pace and tire state;
- dirty-air loss;
- likelihood and cost of overtaking.

This allows realistic pit windows to emerge naturally. A driver may delay a
stop because pitting now rejoins a slow train, not because of an arbitrary
response deadline.

## 9. VSC and Safety Car states

Add a race-control state:

```text
GREEN
VSC
SAFETY_CAR
```

Each state changes:

- lap-time multiplier;
- tire degradation per lap;
- effective pit-lane loss;
- gap evolution;
- field compression;
- restart behavior.

Under VSC, gaps are mostly preserved but the effective pit loss is reduced.
Under a full Safety Car, the field compresses and track position must be
rebuilt relative to the queue.

Start with manually supplied events so the transition rules can be verified.
After that, add circuit-specific probabilities for event occurrence and
duration.

## 10. Stochastic pre-race planning

Before the race, Safety Car timing, degradation, pace, and weather are
uncertain. Monte Carlo simulation can sample these variables across thousands
of possible races.

Strategies should then be compared using:

- expected race time;
- expected finish gap;
- win probability;
- podium or points probability;
- worst-case and best-case outcomes;
- probability that the planned tire stint becomes infeasible.

The fastest mean strategy may differ from the strategy with the highest win
probability, so the optimization objective must be explicit.

## 11. Weather and track evolution

A later phase can add dry, damp, wet, and drying states plus Intermediate and
Wet compounds. Track temperature, rubber evolution, and rain forecasts should
modify compound pace and degradation. This should follow the multi-stop and
Safety Car work because it multiplies the state space substantially.

## 12. Computation strategy

The local action matrix can remain useful for explaining each lap, but its
cells will obtain their values from a much larger future-state calculation.

Recommended methods:

- dynamic programming and memoization for deterministic full-race planning;
- stochastic dynamic programming for small probabilistic state spaces;
- Monte Carlo simulation for Safety Cars, weather, and uncertain degradation;
- Monte Carlo tree search or approximate value functions if traffic and field
  interactions make exact search impractical.

## Multi-team race architecture

After the single-car planner and environment are validated, introduce three
teams with one car each. Four teams can be added after performance and state
complexity are understood.

Before the race, each controller receives public race information and produces
a structured main plan:

```json
{
  "starting_compound": "MEDIUM",
  "planned_stops": [
    {
      "target_lap": 24,
      "window_start": 21,
      "window_end": 27,
      "new_compound": "HARD"
    }
  ],
  "contingencies": {
    "early_safety_car": "Consider Hard after lap 8",
    "high_degradation": "Convert to two stops",
    "undercut_threat": "Cover when the following car is close"
  }
}
```

This plan is a baseline, not a forced script. During the race, the controller
may preserve, adjust, or abandon it.

Each lap, a team receives a structured observation containing only information
it is permitted to know:

```text
lap and laps remaining
own position and gaps
current compound and tire age
estimated degradation
remaining tire inventory
race-control state
visible competitor compounds and previous actions
predicted pit-exit position and traffic
```

It returns a validated action:

```text
Stay Out
Pit available compound
Optional pace mode: Conserve, Normal, or Push
```

Public information includes positions, approximate gaps, visible compounds,
pit stops, and race-control status. Private information includes a team's own
plan, tire inventory details, internal estimates, and controller memory.

## Decision timing and information

The simulator must define when a team can observe another team's stop.

The preferred final model is track-order sequential decision-making:

```text
First car reaches pit entry and acts
                 |
                 v
Second car observes the action if there is enough reaction time
                 |
                 v
Third car acts with the information available at its pit-entry time
```

Initially, it is acceptable to let following cars observe all earlier cars'
same-lap actions. A later reaction-time rule can make close cars decide
effectively simultaneously while cars farther behind can react.

The information rule must be fixed before comparing controllers so no agent
receives future information unavailable to its competitors.

## Non-LLM controllers before AI-agent integration

Build several controllers against the same observation/action interface:

### Fixed-plan controller

Follows the dynamic-programming pre-race plan regardless of race events. This
is the simplest baseline.

### Rule-based reactive controller

Uses inspectable rules such as:

```text
Cover a close rival's stop
Pit under VSC when the reduced loss is worthwhile
Switch to two stops when observed degradation exceeds a threshold
Fit Soft for a sufficiently short final sprint
```

### Game-theory controller

Extends the current sequential first-car/second-car reasoning. It predicts
competitor responses and selects the action with the best continuation value
from the full-race planner.

### Optional planning or reinforcement-learning controller

Can be added if the course values comparison between AI methods. It should use
the same observations, actions, and environment as every other controller.

These controllers validate the environment and provide meaningful baselines
before an LLM agent is introduced.

## Final independent AI team agents

Each team agent should have its own isolated context, observation history,
pre-race plan, and memory. The same underlying model may control multiple
teams, but a single shared prompt must not decide all cars together.

The LLM should return structured actions rather than directly calculating or
editing the physical race state. The environment validates legality and then
resolves the transition.

The agent's primary objective should emphasize finishing position while also
accounting for time gap, retirement, and illegal strategy penalties. A smooth
utility is preferable to position points alone when only three cars compete.

Before finalizing the course proposal, confirm whether the professor requires
LLM-based agents specifically or accepts planning, game-theory, or
reinforcement-learning agents. The architecture supports all of them.

## Experimental evaluation

Use fixed random seeds so every controller can race under identical events.
Compare:

- finishing position and win rate;
- total race time and gap to the winner;
- DNF and illegal-action rate;
- time gained or lost through pit decisions;
- number and quality of deviations from the pre-race plan;
- performance under no event, early Safety Car, late Safety Car, rival
  undercut, high degradation, and traffic scenarios;
- consistency across repeated races;
- computation time and action validity.

The primary comparison should be between fixed-plan, rule-based, game-theory,
and final AI-agent controllers. This demonstrates whether an agent adds value
beyond a strong deterministic base strategy.

## Recommended implementation order

### Phase 1: Deterministic dynamic-programming planner

#### 1.1 Define full-race input models — Complete

- Add a `FullRaceConfig` containing race length, track base time, pit loss,
  maximum stops, fuel effect, and dry-compound requirements.
- Add immutable compound parameters for Soft, Medium, and Hard, including a
  per-lap warm-up penalty profile.
- Add a `TireSet` model containing compound, initial age, and new/used status.
- Add a hashable tire inventory suitable for dynamic-programming cache keys.
- Validate impossible inputs such as negative tire age or an empty inventory.

Implemented in `full_race/models.py`. Fuel is a shared environment input named
`lap_1_fuel_time_loss`; it is identical for every car and is not part of an
individual strategy state. Fuel quantity is not chosen by teams.

#### 1.2 Define the planning state — Complete

- Add an immutable `StrategyState`.
- Store current lap, compound, tire age, inventory, compounds used, completed
  stops, and the current warm-up profile step.
- Exclude accumulated elapsed time from the state.
- Verify that equal states produce equal hashes and cache keys.

#### 1.3 Define legal actions — Complete

- Add `Stay Out`.
- Generate one pit action for each available physical tire set.
- Prevent use of an unavailable set.
- Enforce the configured maximum number of stops.
- Require every ordinary pit stop to change compound; never generate actions
  such as `Medium -> Medium` in the simplified dry-race planner.

This is an intentional state-space restriction. A plan may return to a
compound later, such as `Medium -> Hard -> Medium`, but two consecutive stints
cannot use the same compound. Exceptional same-compound replacements for tire
damage, a puncture, or special race-control conditions are deferred until the
environment explicitly models the event that justifies them.

#### 1.4 Implement lap physics — Complete

- Calculate compound-specific degradation.
- Add the fuel-load effect for the current lap.
- Apply the compound's per-lap warm-up profile beginning on the out-lap.
- Keep this physics independent of the planner.
- Add unit tests with hand-calculated lap times.

Implemented in `full_race/physics.py`. It returns an inspectable breakdown of
track base time, shared fuel loss, compound offset, degradation, and warm-up.
Pit loss and state mutation remain reserved for Step 1.5.

#### 1.5 Implement state transitions — Complete

- Implement the `Stay Out` transition.
- Implement pitting at the end of the current lap.
- Complete the current lap on the old tire.
- Add pit-lane loss and consume the selected tire set.
- Begin the following lap on the new tire at age zero.
- Add transition tests for lap, tire age, inventory, stops, and compounds used.

Implemented in `full_race/transitions.py`. Every transition returns both an
inspectable immediate-time result and a new immutable planning state. A pit
decision on lap `L` completes lap `L` on the old tire, adds pit-lane loss to
that lap, consumes the selected physical tire set, and starts lap `L + 1` on
that set at its configured initial age and the first warm-up step. Staying out
advances the lap, tire age, and warm-up step without changing the inventory or
stop count. Illegal actions are rejected through the shared legal-action rules.

#### 1.6 Implement terminal legality — Complete

- Define a terminal state as `state.lap == race_laps + 1`, meaning every
  configured racing lap has been completed.
- Treat `state.lap <= race_laps` as non-terminal and reject any state beyond
  `race_laps + 1` as structurally invalid.
- At a terminal state, require at least `minimum_compounds` distinct compounds
  in `compounds_used`.
- Preserve the terminal compound check even though every generated pit action
  changes compound: a zero-stop finish can still violate the minimum-compound
  rule.
- Keep inventory exhaustion legal if the car has a current tire; an empty
  remaining inventory does not itself invalidate a finished race.
- Reject internally impossible states, including a current tire also appearing
  in remaining inventory, unknown tire-set IDs, invalid ages or warm-up steps,
  and stop counts inconsistent with consumed sets.
- Return zero future cost for a legal finish and infinity for an illegal
  finish, so the Bellman solver in Step 1.7 can compare branches directly.
- Keep terminal classification separate from action generation and lap
  physics, with focused tests for legal, illegal, and non-terminal states.

Implemented in `full_race/terminal.py`. Configuration-specific validation
rejects impossible tire, inventory, age, warm-up, compound, stop-count, and lap
states. A legal finish returns zero future cost; a completed strategy that
misses the minimum-compound rule returns infinity.

#### 1.7 Implement the memoized Bellman function — Complete

- Enumerate legal actions from a state.
- Calculate immediate cost and the next state.
- Recursively calculate the best future cost.
- Cache the result for every state.
- Use deterministic tie-breaking so repeated runs return the same plan.

Implemented in `full_race/solver.py`. Each solver instance owns one race
configuration and a state-to-result cache. It stores the minimum remaining
time and exact best action for every visited state, uses terminal legality as
the base case, exposes cache statistics, and preserves stable action ordering
for equal-time choices. It deliberately returns one best continuation for now;
exact alternative paths are added in Phase 2 without discarding pit timing.

#### 1.8 Optimize the starting compound — Complete

- Create an initial state for every legal starting tire set.
- Consume the selected starting set.
- Run the Bellman function from each initial state.
- Select the starting tire with the lowest total race time.

Implemented in `full_race/optimizer.py`. The initial Phase 1 inventory is
restricted to exactly one available new set of each dry compound: one Soft,
one Medium, and one Hard. The underlying tire models retain support for used
and additional physical sets so this restriction can be relaxed later.

All three starting sets are prepared during the formation lap and therefore
begin fully warm; no warm-up penalty is charged on lap 1. One shared Bellman
solver evaluates every starting state, retains all three comparisons, ignores
infinite illegal results when selecting the winner, and uses canonical set-ID
order for deterministic exact ties.

#### 1.9 Recover and display the best strategy — Complete

- Store the best action for each visited state.
- Follow the stored policy from lap 1 to the finish.
- Produce stints, compounds, pit laps, stint lengths, and stop count.
- Report total race time, pit loss, and estimated degradation loss.

Implemented in `full_race/plan.py`. Policy recovery follows the already-solved
Bellman actions forward without re-optimizing them. It reconstructs and ranks
the best conditional plan for each starting compound, preserves exact lap and
physical-set choices, extracts pit stops and stints, and reports additive base,
fuel, compound, degradation, warm-up, and pit-loss components.

Every recovered plan is checked against its Bellman value and legal terminal
state. The formatter shows all three starting-compound comparisons and a full
lap-by-lap account of the overall winner. These are three conditional optima,
not yet the globally best `K` paths; that broader alternative search remains
in Phase 2.6.

#### 1.10 Validate against exhaustive search — Complete

- Build three- to six-lap test races.
- Enumerate every legal strategy without dynamic programming.
- Compare the DP result with exhaustive search.
- Add hand-calculated tests for starting-tire and stop-lap decisions.
- Measure cache hits and number of evaluated states.

Implemented in `full_race/validation.py`. For races of at most six laps, a
separate depth-first enumerator visits every legal exact action path without
memoization or Bellman continuation values. It discards rule-breaking terminal
finishes, preserves deterministic action order, and compares the exhaustive
best time and exact action sequence with Bellman for every starting compound
and for the overall starting-tire winner.

The validation report records legal strategy counts, Bellman evaluated states,
and cache hits. Tests cover hand-calculated timing, race lengths three through
six, nontrivial compound degradation and warm-up, illegal terminal paths, the
exponential-run safety limit, deterministic exact paths, and immutability.

#### Phase 1 completion gate

Phase 1 is complete. The planner selects the same legal strategy as independent
exhaustive search for all tested three- to six-lap races, returns reproducible
conditional plans from lap 1, and leaves the existing two-car simulator
unchanged.

The completed planner is also exercised on a 61-lap historical case in
`full_race/scenarios.py`. The 2019 Singapore green-flag model selects
Hard-to-Medium with a lap-36 stop when the starting tire is free. Conditional
on the historical Soft start, it selects Soft-to-Hard with a lap-18 stop,
compared with Vettel's lap-19 and Leclerc's lap-20 stops. This full-distance
case uses Bellman memoization, not exponential exhaustive enumeration, and is
explicitly documented as a simplified counterfactual without traffic or race
control.

### Phase 2: Full deterministic environment

#### 2.1 Create a lap-by-lap environment — Complete

- Add an environment-owned car state separate from planner state.
- Implement reset, observe, validate action, step, and finish operations.
- Make the environment the only component allowed to mutate race state.

Implemented in `full_race/environment.py`. The environment executes exactly
one complete lap per validated action, owns accumulated time and append-only
history, distinguishes a physical finish from a legal finish, rejects actions
without mutation, resets cleanly, and produces identical results for identical
inputs.

Information is deliberately separated into three levels:

- authoritative environment truth contains the exact immutable strategy state
  needed by physics;
- the public snapshot exposes the visible compound, physical laps in the
  current stint, stop count, lap, and finish status;
- the own-team observation additionally exposes its physical set ID, total
  tire age, remaining inventory, compounds used, legal actions, and elapsed
  time, but not internal warm-up or future degradation calculations.

`CarPerformanceParameters` reserves clean-air pace, degradation, and warm-up
modifiers for each future car. Phase 2.1 initially used their neutral values
(`0.0`, `1.0`, and `1.0`); Phase 2.4 activates non-neutral profiles through
the same environment interface.

#### 2.2 Check planned strategies in the environment — Complete

- Feed the recovered plan into a fixed-plan controller.
- Execute it from lap 1 through the finish.
- Verify compounds, tire ages, inventory, and stops after every lap.
- Assert that the environment's total time matches the DP value.

Implemented in `full_race/controllers.py` and
`full_race/plan_execution.py`. The fixed-plan controller privately stores one
recovered Bellman plan, checks the own-team observation against the expected
lap, tire set, compound, and age, and returns that lap's planned action. It
never receives or modifies the environment's internal state.

The execution checker starts the environment on the planned tire, submits one
controller action per observation, and compares every executed lap, physics
component, pit loss, cumulative time, resulting state, terminal legality, and
final total with the plan. It raises immediately on drift rather than silently
choosing a fallback. All three conditional starting plans pass both the small
hand-calculated race and the 61-lap Singapore scenario.

#### 2.3 Support repeated pit stops — Complete

- Continue the race after every stop.
- Verify one-, two-, and three-stop plans.
- Enforce inventory and compound rules during execution, not only planning.

The existing immutable transition and environment loop were intentionally
general enough to continue after a stop. Phase 2.3 completes that behavior
with dedicated repeated-stop verification. A six-lap Bellman case requires
all three dry compounds, forcing two stops for every starting-tire choice;
all three recovered plans execute through the controller and environment with
matching lap states, histories, and final times.

Environment tests verify tire-age and warm-up resets after each stop, physical
set consumption, accumulated pit losses, stop counts, and uninterrupted race
execution. Illegal reuse of a consumed set, consecutive same-compound stops,
and stops beyond the configured limit are rejected without changing time,
history, or state. A separate four-set environment case executes three stops
to prove that the environment itself is not limited to the standard one-set-
per-compound planner inventory. The ordinary Phase 1 optimizer still starts
with exactly one new Soft, Medium, and Hard set.

#### 2.4 Activate configurable car performance — Complete

- Activate the car parameters introduced in Step 2.1: clean-air pace offset,
  degradation multiplier, and warm-up multiplier.
- Keep the initial multi-car baseline neutral for every team so all cars have
  the same race pace and tire behavior.
- Apply modifiers inside authoritative physics without revealing exact hidden
  values through the public observation.
- Keep general car pace separate from tire degradation and warm-up behavior.
- Verify that all-neutral cars reproduce the reference physics exactly.
- Add unequal parameters only as a later controlled experiment and verify that
  equal strategies preserve pace differences while tire multipliers change
  stint behavior.

Implemented with one immutable `CarPerformanceParameters` profile shared by
the optimizer, Bellman solver, transitions, plan recovery, execution checker,
and environment. Clean-air pace is an additive per-lap offset; raw compound
degradation and warm-up losses are multiplied independently. The adjusted
components remain visible in authoritative lap and race-time breakdowns, but
the exact profile is absent from public race observations.

Every recovered plan records the profile that generated it. Environment
checking uses that profile automatically and rejects an explicitly mismatched
profile before execution. Neutral profiles preserve the existing Singapore
scenario and other reference results. Tests also show that non-neutral plans
match exhaustive search and environment execution, and that a higher
degradation multiplier can move an optimal Soft-tire stop earlier.

#### 2.5 Add driver pace modes and effective tire wear — Complete

- Keep physical tire age and effective tire wear as separate environment state.
- Add `Conserve`, `Normal`, and `Push` driver modes.
- Give each mode an immediate pace adjustment and a deterministic wear
  increment.
- Calculate degradation from effective wear while advancing physical age by
  exactly one completed lap.
- Apply the wear increment after timing the current lap, so it affects future
  degradation rather than retroactively slowing the push lap.
- Reset both age and wear to the selected set's configured initial values after
  a pit stop.
- Verify that executing an all-`Normal` plan exactly matches the Phase 1 DP
  result.
- Test that pushing is faster immediately but slower later, while conserving
  produces the inverse tradeoff.

Implemented with separate physical age and integer effective-wear units, where
`100` units equal one Normal lap. The standard synthetic profile uses Conserve
(`+0.25 s`, `80` wear units), Normal (`0.00 s`, `100` units), and Push
(`-0.20 s`, `130` units). Mode pace applies immediately; its wear increment is
stored only after the lap and therefore changes future degradation. A newly
fitted set resets age and wear to its configured initial condition even when
the driver Pushes on the pit-in lap.

`StayOut` and `Pit` now carry a mode and default to Normal, preserving earlier
callers. Existing race configurations enable only Normal, while a controlled
configuration can enable all three modes and let Bellman optimize mode and pit
choice together. Effective wear is part of the hashable planning state,
own-team observation, lap history, recovered plan, and fixed-controller drift
checks; it is deliberately absent from the public observation.

Tests prove that Normal reproduces all previous results, Push is faster now
but degrades later laps, Conserve can be optimal early before a final Push,
used and new sets reset wear correctly, Bellman mode sequences match exhaustive
enumeration, and mode-optimized plans execute with identical environment wear
states and times.

#### 2.6 Return alternative strategies — Complete

- Retain the best `K` exact action paths rather than only the optimum.
- Preserve exact pit laps even when candidates share a compound sequence.
- Remove only exact duplicates; do not collapse earlier and later stops merely
  because they use the same compounds.
- Report compound family, exact timing, and time lost relative to the fastest
  plan separately.

Implemented with a separate memoized `KBestStrategySolver`, leaving the
existing one-best Bellman solver unchanged. Each cached candidate is a linked
continuation containing its first action, next state, and child rank, so full
action tuples are reconstructed only for returned plans. Legal terminal states
provide one empty zero-cost continuation; illegal finishes provide none. `K`
must be between 1 and 50.

The shared `build_plan_from_actions` function now constructs both ordinary and
K-best plans, ensuring identical transition, tire, effective-wear, legality,
and timing checks. Results contain up to K plans for every physical starting
set plus the true global top K. Deduplication uses the starting set and entire
lap-action sequence; plans with the same compounds but different pit laps,
physical sets, or driver modes remain distinct.

Output reports exact rank, delta to the fastest plan, compounds, pit laps,
mode counts, family membership, evaluated states, cache hits, and candidate
combinations. Tests prove rank one equals the original Bellman result, every
returned plan executes exactly in the environment, and conditional top-K
times and action sequences match exhaustive enumeration on a small race.

A second family-constrained solver now addresses strategic diversity directly.
It enumerates every legal compound sequence allowed by the one-set-per-
compound inventory, requires Bellman to complete that sequence, and optimizes
pit timing and driver modes within it. The family report ranks only the single
fastest exact plan from each family, so nearby stops from one dominant family
cannot hide alternative compounds or stop counts. The exact K-best report is
retained separately for timing sensitivity and Phase 2.7 pit windows. Small-
race tests compare the optimum in every family against exhaustive enumeration
and execute every returned family plan through the environment.

#### 2.7 Calculate pit windows — Complete

- Re-evaluate nearby stop laps around the optimum.
- Define windows by time-loss thresholds such as 0.25 and 1.0 seconds.
- Report narrow and broad isolated pace-based windows for every planned stop.
- State explicitly that membership in one window means similar single-car
  elapsed time, not tactical equivalence against a rival.

Implemented as an isolated timing-sensitivity layer over the best plan from
each selected compound family. For one stop at a time, every legal candidate
lap is tested while the starting set, compound sequence, physical destination
sets, and all other stop laps remain fixed. A constrained Bellman solver then
re-optimizes driver modes for the forced schedule, and the resulting exact
action path is executed through the shared transition and plan builder. Pit
loss, old-tire in-lap physics, next-lap new-tire warm-up, degradation, fuel,
and mode effects are therefore included consistently.

The default narrow window contains contiguous laps around the optimum within
0.25 seconds; the broad window uses 1.00 second. Both thresholds are
configurable and are guidance rather than action restrictions. Reports cover
every stop of every selected family and label the result as isolated
single-car elapsed-time sensitivity, not an undercut, traffic, or rival-response
calculation. Tests cover threshold validation, ties, contiguity, two-stop
isolation, fixed families, mode re-optimization, and report formatting.

#### Phase 2 completion gate — Complete

Phase 2 is complete when every returned plan can execute through the same
environment with an identical predicted time and all illegal actions are
rejected consistently.

Implemented as an executable gate covering conditional Bellman plans,
starting-tire-conditional exact K-best plans, the optimum from every compound
family, and every candidate plan returned by pit-window analysis. Exact action
paths are deduplicated before execution. Each unique plan is then run through
the authoritative environment and checked lap by lap for matching state,
timing, tire age, effective wear, warm-up, pit loss, and legal finish.

At every reachable state, the gate compares the model and environment legal
action lists, submits every generated-illegal combination of tire set and
driver mode to both transition paths, and proves rejection leaves the
environment unchanged. It also checks unknown starting sets and actions after
the finish. The gate prints an auditable pass report with plan, lap, rejection,
and maximum timing-difference counts.

### Phase 3: Three cars and non-LLM controllers

#### 3.1 Generalize the environment to three cars — Complete

- Give every car its own pace, tires, inventory, and strategy state.
- Advance all cars through the same race clock.
- Maintain cumulative elapsed time for each car.

Implemented with a synchronized `MultiCarRaceEnvironment` that requires three
uniquely identified one-car entrants. One shared lap clock coordinates three
independent immutable strategy states, elapsed times, tire inventories, car
performance profiles, and histories. Reset accepts one starting-tire action
per car, and a joint step accepts exactly one race action per car.

Joint actions are atomic: every identifier and action is validated before any
transition is calculated or committed. One invalid action rejects the entire
lap without changing a state, elapsed time, inventory, or history. Legal joint
steps reuse the existing authoritative single-car transition and physics for
each entrant, then commit all three results and advance the shared clock once.
The established pit convention remains unchanged: the pit-entry lap uses the
old tire and charges pit loss; the selected tire begins the following lap.

Each team view contains its own exact tire set, wear, inventory, elapsed time,
and legal actions. Competitor views expose only identity, visible compound,
stint laps, stops, and finish status. Initial timing offsets are stored for
future grid and gap construction, but Phase 3.1 does not yet derive positions
or interactions from them. Tests prove synchronization, atomic reset and step
failure, independent inventories, simultaneous stops, different compounds,
private-state filtering, per-car performance isolation, deterministic finish,
and exact equivalence with three interaction-free single-car environments.

#### 3.2 Calculate positions and gaps — Complete

- Sort active cars by completed distance and elapsed time.
- Calculate gaps to the car ahead and behind.
- Update order after pit stops and normal laps.
- Add tie-breaking for equal times.

Implemented with an immutable field classification at reset and after every
joint lap. Cars are ranked first by completed distance and then by cumulative
elapsed time. Timing ties within `1e-9` seconds preserve the preceding track
order; initial ties preserve configured grid order. Each classified car stores
its unique position, completed laps, elapsed time, gaps to the leader, car
ahead, and car behind, plus positions gained or lost during the completed lap.

Initial time offsets establish the lap-one grid and remain part of cumulative
timing. After all three lap transitions commit atomically, the environment
reclassifies the field before publishing the next-lap observations. Pit loss
therefore changes rejoin order at the correct boundary. Starting and ending
classifications are retained in every joint-lap record, and the race result
contains the final classification.

For Phase 3.2 only, a cumulative-time crossover on a normal lap produces an
automatic timing position change. Phase 5 will replace this temporary rule
with catching, attack eligibility, and successful or failed pass outcomes.
Tests cover initial order, adjacent and leader gaps, pit-cycle changes,
temporary timing overtakes, stable ties, position-change signs, shared public
views, final order, and preservation of all Phase 3.1 physics.

#### 3.3 Define the controller interface — Complete

- Create a standard observation object.
- Create a standard structured action object.
- Validate actions before applying them.
- Ensure controllers cannot directly modify the environment.

Implemented a shared `RaceController` protocol with separate pre-race and
in-race methods. Starting decisions contain `SelectStartingTire`; race
decisions contain `StayOut` or `Pit`, an explanation, and an optional typed
strategy label. Frozen observations and decisions form the boundary, and no
environment reference is passed to controllers.

`MultiCarRaceRunner` maps exactly one controller to each entrant, constructs
private pre-race observations, and calls all controllers exactly once from the
same start-of-lap snapshot. It collects all outputs before validation, checks
decision type, ownership, tire availability, and observed legal actions, and
only then submits the joint action. A malformed or illegal decision prevents
the shared lap from advancing. Dedicated configuration, decision, and illegal
action errors make failures explicit.

Every valid decision is logged with its reason, strategy label, position and
gap before and after, authoritative lap time, and pit loss. Rejected legal-
looking actions are logged as illegal without mutating the race. The runner
can operate one lap at a time or execute to a `ControlledRaceResult` containing
the environment result and complete decision history.

Public competitor timing now includes the last completed total lap time and a
pit-lap flag. Lap 1 reports no previous time. The value includes pit loss when
applicable, while the internal breakdown, exact wear, remaining sets, driver
mode, and performance parameters remain private. Tests cover controller
mapping, snapshot consistency, wrong types and owners, unavailable tires,
atomic illegal decisions, public last-lap timing, explanation logs, and fully
deterministic scripted races.

#### 3.4 Add the fixed-plan controller — Complete

- Load the DP strategy before the race.
- Follow its pit laps and compounds exactly.
- Use it as the first multi-car baseline.

Implemented `FixedPlanRaceController` as a strict adapter around the existing
single-car `FixedPlanController`. It implements the common controller protocol,
selects the recovered plan's physical starting set, returns the exact planned
action and driver mode on every lap, supplies deterministic explanations, and
labels every race decision `PLANNED`.

Before reset, it validates car ownership, race distance, performance profile,
starting compound, and every required physical tire set. During execution it
reuses the established lap, compound, set, physical-age, effective-wear, and
legality checks. A position change never alters its schedule; any private-state
deviation raises `PlanDeviationError` rather than silently replanning.

The CLI can now run the three Singapore conditional Bellman plans together:
Soft-to-Hard, Medium-to-Hard, and Hard-to-Medium. Each executed total matches
its isolated prediction plus the configured grid-time offset, while the shared
environment produces positions, gaps, pit decisions, and explanations. Tests
cover protocol compatibility, exact action paths and modes, pit explanations,
predicted-versus-executed times, and pre-race rejection of race-length or
performance mismatches.

#### 3.5 Add the plan-aware reactive controller — Complete

- Follow the original DP plan when no rival creates a credible threat.
- Advance a planned stop only when the response lap lies in the early portion
  of that stop's existing broad pit window.
- Cover only the car that was directly behind before pitting, and only when a
  one-lap worn-versus-fresh pace estimate can erase the observed pre-stop gap.
- Suppress the original target stop after an early cover so the same physical
  tire is not selected twice.
- Use deterministic legal fallbacks and log the calculation behind every
  `PLANNED`, `COVER`, or `FALLBACK` decision.

Implemented as `PlanAwareReactiveController`. It owns the DP reference plan
and its already-calculated pace-based pit windows. The broad window provides
the allowed timing range, capped strictly before the reference pit lap; it is
not itself treated as proof of an undercut. The threat calculation uses only
information legitimately retained from consecutive controller observations:
the prior track order and gap, the rival's publicly visible stop and new
compound, and the controller's private current wear. It compares the planned
old-tire lap with the rival's estimated first fresh-tire lap, including fuel,
compound pace, degradation, warm-up, pace mode, and the shared simple car
profile assumption.

Because a trailing rival commits later in track order, its stop on lap L is
first observable to the car ahead at the start of lap L+1, so this baseline
can cover only on that following lap. Phase 3.6 separately allows an eligible
following car to observe an earlier-running leader's same-lap commitment. Tests prove
that a close direct follower triggers a cover inside the window, a distant
follower does not, a response before the window is ignored, the original stop
is suppressed after covering, the explanation is auditable, and all three
cars can still finish legally.

#### 3.6 Define sequential pit-entry timing — Complete

- Collect private pace modes simultaneously from one start-of-lap snapshot.
- Process pit decisions afterward in current track order.
- Reveal each earlier commitment only when the following car has enough modeled
  reaction time.
- Record the precise commitments visible to every controller.
- Combine pace and pit choices and execute the three actions atomically.

Implemented separate `PaceDecision` and `PitDecision` messages. Pace remains
private because it applies over the complete lap. At the pit-entry stage, the
classification at the beginning of that lap fixes the decision order. A later
car may receive a `PublicCommittedPitDecision` containing the earlier car,
position, pit/stay choice, and destination compound, but never its physical
tire-set ID, pace mode, private explanation, wear, inventory, resulting lap
time, or future position.

Visibility uses the timing separation between the two cars at the decision
snapshot. The default `pit_reaction_time_seconds` is 1.0 second: an earlier
commitment is visible when the later car's gap to that car is at least one
second. Setting it to zero recovers the perfect-information Stackelberg case.
The value is an explicit simplified assumption rather than a claimed universal
F1 reaction time and can be varied in later experiments.

The runner validates each sequential commitment without mutating the race.
Only after every legal decision is collected are the combined `StayOut(mode)`
or `Pit(set, mode)` actions submitted to the environment as one atomic joint
step. Tests cover perfect information, filtered per-rival visibility, a
follower matching a visible leader stop, dynamic decision order after a
position change, hidden private set IDs, auditable exposure logs, and rejection
of an illegal later action without advancing the environment.

#### 3.7 Connect game theory to continuation values — Complete

- Build the current action matrix for relevant competing cars.
- Use full-race DP values for the future portion of each cell.
- Preserve the first-car-acts, following-car-responds order.
- Compare game-theory decisions with fixed and rule-based decisions.
- Keep exact pit timing in every continuation, even when compound sequences
  match.
- Classify `UNDERCUT`, `COVER`, `OVERCUT`, or `INDEPENDENT` only relative to a
  named rival, its observed or predicted stop, and the cars' track order.
- Allow two continuations from the same compound family to remain separate
  tactical plans when their relative timing and interaction differ.

Implemented `SequentialGameTheoryController` with a complete current-lap
three-car action tree. Pace remains the private DP base-plan choice from Phase
3.6. Pit actions contain stay out plus every legal physical set, displayed by
compound. Each joint-action leaf applies the authoritative current transition
and calculates, for every car:

```text
current cumulative time + immediate lap/pit cost + Bellman continuation
```

The leaf stores one predicted finish-time vector. Predicted classification is
derived by sorting that same vector; position and time are not separate payoff
models. Backward induction lets the third car choose its best leaf, the second
car choose after the third car's rational response, and the first car choose
after both later responses. Cars compare predicted position first and their
own finish time second, with base-action-first ordering as the deterministic
tie-break.

The controller reconstructs its own continuation state exactly. Rival states
use only public compounds, stint ages, stop counts, observed compound history,
and the current shared equal-performance assumption; effective wear is
estimated as normal-lap wear and private inventories are never read. If all
prior commitments are visible, the controller evaluates its game subtree. If
the Phase 3.6 reaction threshold hides any required earlier commitment, it
cannot condition on that action and follows its independent DP/base-plan
choice. Thus zero reaction time is the perfect-information Stackelberg case,
while the one-second default is explicitly a bounded-information baseline.

Every controller retains an auditable `GameDecisionAnalysis` containing its
legal alternatives, the rationally resolved joint action at each branch, the
single time-derived outcome vector, and its selected action. Pairwise
`UNDERCUT`, `COVER`, and `OVERCUT` labels are attached only to named visible
rivals; otherwise decisions remain `PLANNED` or `INDEPENDENT`. The CLI option
`--three-car-game` executes a complete scenario with three game controllers.
Tests verify time-to-position derivation, immediate-plus-Bellman leaf values,
complete backward-induction branches, informed and hidden-decision behavior,
legal finishes, and deterministic execution.

#### Phase 3 completion gate — Complete

Phase 3 is complete when three cars can finish a deterministic race using
different controllers, with reproducible positions, gaps, pit histories, and
legal tire strategies.

The executable gate now runs one fixed-plan controller, one plan-aware
reactive controller, and one sequential game-theory controller in the same
three-car race. It repeats the race and requires identical output, checks one
legal decision per car per lap, verifies the fixed controller's exact Bellman
actions and time, audits final positions and timing gaps, requires a legal pit
history for every car, and confirms that the game controller evaluated actual
backward-induction branches. Run it with `--validate-phase-3`.

### Phase 4: Race-control states

#### 4.1 Add race-control state — Complete

- Define `GREEN`, `VSC`, and `SAFETY_CAR`.
- Include current state, end-of-lap announcements, and restart status in observations.
- Add deterministic event schedules to race configuration.

Implemented as start-of-lap public state with environment-private scripted or
seeded-Markov evolution. A scripted entry defines its first controlled lap and
integer duration;
overlapping, unordered, out-of-race, explicit `GREEN`, and invalid-duration
entries are rejected. Every team receives the same `RaceControlStatus`, which
contains elapsed controlled laps, an end-of-current-lap announcement, and a
green-restart flag; exact remaining duration is intentionally hidden. Every
controller decision record stores the public status it observed. Empty
scripted schedules remain green throughout.

#### 4.2 Implement VSC behavior — Complete

- Apply controlled lap-time deltas.
- Reduce tire degradation.
- Preserve relative gaps approximately.
- Reduce effective pit loss.

Implemented with configurable `VSCParameters`. During a complete VSC lap,
non-pitting cars are brought to a common controlled target based on track base
time, shared fuel penalty, and the configured VSC delta; the target never makes
an unusually slow car faster. Driver-mode pace differences are therefore
neutralized by the control adjustment. Physical tire age still advances once,
while effective wear uses the reduced VSC multiplier. A pit action receives
the reduced loss determined by the state of that action's lap, so a stop on the
last VSC lap retains its VSC loss even when the next lap returns to green.
The environment injects only the active status into transitions; ordinary
planner calls default to green physics, leaving future scheduled events out of
the pre-race Bellman calculation. Lap records retain both the active state and
the inspectable race-control adjustment.

#### 4.3 Implement Safety Car behavior — Complete

- Apply Safety Car lap times and low degradation.
- Compress gaps and form a queue.
- Preserve ordering rules through pit cycles.
- Implement restart state and restart gaps.

Both race-control sources share one runtime director. Scripted mode remains
available for historical replay and exact tests. Markov mode uses a local seed
and configurable probabilities for `GREEN` deployment, VSC continuation and
escalation, and age-dependent Safety Car continuation. Before teams decide,
the director samples the next-lap state and publishes `ending_this_lap` only
when a controlled period will end after the current lap. The current lap still
uses controlled physics; a Safety Car-to-green transition marks the following
lap as `is_restart`.

Safety Car laps use configurable controlled timing, reduced wear, and reduced
pit loss. The environment first applies individual lap and pit results, derives
the provisional post-pit order, and then compresses gaps in that order.
Intermediate laps retain a configured fraction of excess gap; the announced
final lap forms the configured queue. Compression updates authoritative lap
and cumulative times through `gap_compression_gain`, keeping timing records
consistent without allowing compression to reverse the provisional order.

#### 4.4 Add race-control strategy rules — Complete

- Let controllers compare stopping now with staying out.
- Allow a Safety Car to change stop count and compound sequence.
- Replan the remaining race after each state transition.

Implemented through a reusable `RaceControlContinuationSolver` and
`RaceControlAdaptiveController`. The solver reconstructs the car's exact
private strategy state, evaluates every legal current action with the active
VSC or Safety Car physics, and combines its immediate cost with the minimum
expected continuation. Decision nodes choose actions after public information;
chance nodes use public age-dependent continuation and escalation beliefs.
An ending Safety Car has a known green continuation, while a non-ending
controlled lap includes another guaranteed controlled lap before the next
announcement.

After control returns to green, the existing Bellman solver supplies the
continuation policy. This is deliberately receding horizon: future incidents
after a green return are not predicted, and the controller replans if one
actually occurs. The search is unrestricted across remaining physical sets,
so its executed continuation may change pit timing, compound family, or stop
count while retaining all tire and finish rules. Every action alternative,
immediate time, expected continuation, selected action, original-plan action,
and deviation is retained for audit. The same continuation solver is the
intended leaf-value engine for the later multi-player strategic layer; 4.4 is
an independent car-versus-nature MDP, not yet a game-theory equilibrium.

#### 4.5 Validate scripted scenarios — Complete

- Test no event, early VSC, late VSC, early Safety Car, and late Safety Car.
- Verify event durations, reduced pit loss, field compression, and restarts.

Implemented as an executable 50-lap, three-car integration gate containing
five deterministic games: a green baseline, early and late VSCs, and early and
late Safety Cars. The short races remain unit tests for exact mechanics; this
full-distance gate gives degradation and a realistic pit loss time to affect
strategy. Every game is run twice and must reproduce the same complete
result. The gate audits legal finishes, one minimum-cost adaptive action per
car per lap, public event timing, state-specific pit loss, final Safety Car
queue gaps, and the first green restart. Three seeded
Markov sequences must also replay exactly. Its readable report prints the base
plan, actual First Car pit laps, finish time, and important event-boundary laps.
Run it with `python -m full_race --validate-phase-4`.

This gate deliberately validates an independent car-versus-nature MDP. For
example, it may wait until the announced final Safety Car lap when that is the
shortest isolated continuation. Predicting that rivals pit immediately, the
resulting loss of track position, and the value of covering them is not forced
through a heuristic here; it belongs to the later game-theory layer.

#### Phase 4 completion gate — Complete

Phase 4's scripted completion gate is now executable. Seeded Markov lifecycle
tests are also deterministic and replayable; larger statistical evaluation of
many Markov seeds remains deliberately assigned to Phase 6.

### Phase 5: Traffic and overtaking

This phase is deliberately staged. Dirty air, attack behavior, and passing are
not added to the Phase 1 Bellman planner. First implement deterministic,
inspectable interactions; introduce pass probability only after catching,
following, and position changes are correct.

#### 5.1 Define track interaction parameters — Complete

- Add a following threshold, initially around two seconds.
- Add a DRS or attack-eligibility threshold, initially around one second.
- Add track-specific maximum dirty-air pace loss and tire-wear increase.
- Add expected DRS/attack gain, overtaking difficulty, defending advantage,
  and number or quality of passing opportunities.
- Allow tracks to favor the following car through strong DRS and passing zones
  or favor the leading car through dirty air and defensive track position.
- Begin with transparent synthetic values rather than claiming calibrated F1
  measurements.

Implemented as immutable public `TrackInteractionParameters` on
`FullRaceConfig`. The disabled default preserves all Phase 1--4 behavior.
Balanced, attacker-friendly, and defender-friendly synthetic profiles define
following and attack thresholds, a maximum whole-lap dirty-air loss of 0.30
seconds in the balanced case, added effective-wear fraction, attack gain,
failed-attack loss, circuit difficulty, defending advantage, passing
opportunity quality, representative overtake point, pass-exit gap, and a 0.15
second minimum failed-pass separation. All numeric domains and threshold
relationships are validated. Every team receives the same profile in its
pre-race observation. Phase 5.1 stores these inputs only; Phase 5.2 and later
steps will apply them to physics and passing outcomes.

#### 5.2 Add close-following and dirty-air effects — Complete

- Keep clean-air pace as the baseline and apply interaction effects only when
  the following car is inside the configured threshold.
- Scale dirty-air strength continuously with gap instead of switching the full
  penalty on at one boundary.
- Add the resulting track-specific penalty to the following car's current lap
  time.
- Increase its effective tire-wear increment without changing physical tire
  age.
- Preserve the separation between physical age, effective wear, and the
  temporary following penalty.
- Test that the effect disappears outside the following range and grows as the
  gap closes.

Implemented through a pure following-effect calculation and the shared lap
transition. Each car uses only its start-of-lap immediate neighbor and gap.
GREEN strength is `max(0, 1 - gap / following_threshold)`; VSC and Safety Car
effects are zero. Temporary loss is recorded in the timing breakdown. Mode
wear is scaled by the configured fraction and rounded once (Python ties to
even); physical age remains separate. Pit laps use whole-lap exposure on the
outgoing tire. Immutable lap diagnostics retain the neighbor, starting gap,
strength, loss, and added wear. Disabled profiles preserve earlier results.
The planner remains clean-air, and existing timing-crossing classification
remains until passing resolution is implemented. The suite has 241 tests.

#### 5.3 Automatic close-range pace benefit — Complete

Attack is not a separate action or mode. Teams retain pit decisions and
Conserve/Normal/Push pace choices. On GREEN laps with interactions enabled,
the environment automatically grants a benefit relative to the directly
preceding car in the starting classification:

`strength = max(0, 1 - starting_gap / attack_threshold_seconds)`

`time_gain = strength * attack_time_gain`

The existing parameter names are retained; the threshold now defaults to
0.5 seconds for all profiles. At the boundary the gain is zero; at 0.25
seconds the balanced gain is 0.125 seconds. This is a synthetic proximity
benefit, not a literal DRS rule. Dirty-air loss still applies. There is no
additional wear charge or action branch. Whole-lap starting-gap exposure
also applies on pit laps, consistent with 5.2. Lap diagnostics record the
close-range strength and gain, and the timing breakdown subtracts the gain.
Leader, disabled, VSC, and Safety Car cases receive zero benefit. Pre-race
planning remains clean-air; predicting future traffic wear is deferred.
No passing outcome or new order-resolution rule is introduced.

#### 5.4 Add probabilistic background pit-exit traffic — Complete

The three competing cars remain explicitly simulated. Other cars are represented
by an independent Bernoulli background-traffic event after each GREEN pit stop.
This replaces the original proposal to model exact background-car rejoin order.

- `BackgroundTrafficParameters` is disabled by default. Its synthetic enabled
  defaults are probability 0.30 and a conditional 0.80-second delay, with a
  separate configurable seed. Probability is currently constant across teams
  and laps; it is not calibrated race data.
- Every start-of-lap observation publishes `pit_traffic_forecast`: the risk if
  pitting now, conditional on the following lap also being GREEN. Controlled
  laps and the final lap publish a neutral forecast.
- Legal joint actions are validated before any draw. The environment samples
  pitting cars in stable car-ID order using a dedicated local random stream.
  Draws and outcomes stay out of team observations. Reset replays the stream.
- On the immediately following lap, a sampled event adds its delay if that lap
  is GREEN, then expires. A VSC/SC out-lap cancels it without postponement.
  Background delay affects elapsed time and classification, not tire wear.
- Explicit-car dirty-air loss and background delay are additive; the automatic
  proximity benefit is subtracted normally. There is no `max` rule.
- Teams see pending forecast probabilities, not sampled outcomes. Their own
  experienced background loss is reported after the lap. Authoritative lap
  records retain sampled/resolved events, forecasts, draws, and the actual
  `background_traffic_loss` timing component.

The sequential game controller now evaluates current-lap interactions and
projects post-pit order/gaps for each joint-action leaf. It adds one next-lap
explicit following/proximity adjustment for both pit and stay-out alternatives,
plus independent background traffic/no-traffic branches for new stops. Already
pending events are branched on the current lap and are not charged again on
the next lap. Expected position is the weighted position across branch finish
orders; expected time is weighted separately. Decision diagnostics retain every
branch and projected rejoin position, neighbor, gap, and time adjustments.

For example, a projected 1-second rejoin gap in the balanced profile contributes
0.15 seconds of dirty-air loss, while 30% of 0.80 seconds contributes 0.24
seconds of expected background delay: 0.39 seconds in total. Actual background
delay is either zero or 0.80 seconds.

This remains a one-lap traffic-time approximation. Clean-air Bellman values
already include replacement-tire pace and warm-up. No future traffic-wear
forecast, future-stop traffic rollout, pass probability, or passing-difficulty
surcharge is added. Next-lap estimates assume GREEN continuation of a current
GREEN lap; controllers do not inspect private scripted events. Fixed, reactive,
and race-control-adaptive controllers retain their existing objectives and
policies; only the sequential game controller values this risk explicitly.
Single-car execution also supports the event lifecycle, while pre-race planning
stays clean-air. All 262 tests pass, including 17 focused background-traffic tests.

#### 5.5 Calculate pass eligibility and outcome — Complete

Implemented as pure `assess_pass` / `passing_probability` functions and a
separate seeded `PassingDirector`. No Attack action or driver-rating system
is added: drivers have equal ratings, and pace remains Conserve/Normal/Push.

Eligibility uses adjacent pairs in the start-of-lap classification, GREEN,
enabled track interactions, neither car pitting, a starting gap at or below
`attack_threshold_seconds` (default 0.5 seconds), and nonzero passing-opportunity
quality. A car that catches from outside range becomes eligible next lap.
Excluded pairs have zero probability, no score, no draw, and an exclusion reason.

The simplified synthetic score is:

```text
effective difficulty = (overtaking difficulty + defending advantage
                        + 1 - passing opportunity quality) / 3
score = defender clean-air lap time - attacker clean-air lap time
        + attacker close-range benefit - attacker dirty-air loss
        - difficulty_weight_seconds * effective difficulty
P(pass) = 1 / (1 + exp(-(score - score_threshold) / probability_scale))
```

The combined track difficulty replaces separate overlapping track bonuses.
Clean-air lap times already include tire compound, effective wear, warm-up,
car performance, and selected pace, so these are not added again. Background
traffic delay, pit loss, and race-control time adjustments are excluded from
passing ability. The probability is conditional on eligibility.

`PassingParameters` defaults to DISABLED. DETERMINISTIC selects Pass only when
score strictly exceeds the threshold; equality selects No Pass. STOCHASTIC
uses the logistic probability and one local random draw per eligible pair.
Defaults are threshold 0, scale 0.2, difficulty weight 0.5 seconds, and seed 0.
These are transparent synthetic assumptions, not calibrated F1 measurements.
At score offsets -0.4, 0, and +0.4, default probabilities are about 12%, 50%,
and 88%. Sampling is stable in starting track order, resets reproducibly,
and is independent of the background-traffic and race-control streams.

The environment logs immutable `MultiCarLapResult.passing_outcomes`: pair IDs,
starting gap, eligibility/exclusion, score components, probability, mode, seed,
draw, and exactly one Pass/No Pass branch for eligible pairs. Draws and outcomes
are not added to team observations. `applied_to_classification` is explicitly
false in 5.5 diagnostic mode; 5.6 now applies isolated successes. Existing timing
crossovers still change positions, even when a diagnostic says No Pass. Failed
timing (5.7) and consistent three-car resolution (5.8) will connect the remaining
selections to actual classification. The game controller does not yet
use passing branches; full strategic integration remains assigned to 5.11.

All 278 tests pass, including 16 focused passing tests covering the mapping,
range boundaries, exclusions, tire/pace accounting, profile differences,
positive-gap Pass, negative projected-gap No Pass, seeded full-race replay,
stream independence, and unchanged physics/classification.

#### 5.6 Calculate the gap after a successful pass — Complete

- Store a representative primary overtake-point fraction for each track,
  such as `0.60` for a pass occurring 60 percent through the lap.
- At that point, swap the first and second cars and establish a small positive
  `pass_exit_gap` for the new first car.
- Calculate each car's time over the remaining fraction of the lap using its
  pace, tires, chosen mode, and the new following order.
- Define the finishing gap as the exit gap plus the new second car's remaining
  time minus the new first car's remaining time.
- Apply a small minimum positive gap if numerical equality would otherwise
  leave the order ambiguous.
- Verify that an early pass permits more post-pass separation than an
  otherwise identical pass at the final corner.

Implemented in `full_race/successful_pass.py` and the multi-car environment.
Passing remains DISABLED by default. When enabled, an isolated selected Pass
now changes actual lap timing, wear, cumulative time, and classification.
`PassingParameters.apply_successful_passes=False` retains the 5.5 diagnostic
behavior for comparison. There is no pass-back cooldown or new action.

The current lap is split at `primary_overtake_point_fraction`. Pre-pass
following uses the starting snapshot; post-pass following is evaluated for
the former leader at `pass_exit_gap_seconds`. Clean pace, dirty-air loss,
proximity gain, and any background delay are prorated across each portion.
The later pre-pass arrival anchors the pass-completion clock, so neither car
receives a time credit to catch the other. The former leader exits behind by
the configured gap. These synchronization costs are logged explicitly as
`passing_timing_adjustment`, rather than changing classification alone.

The raw finishing gap is exit gap plus the former leader's remaining time
minus the new leader's remaining time. If caught again before the finish, only
a small positive minimum (0.01 seconds by default) preserves the one-pass-per-
car-per-lap branch; the clamp cost is logged. This is not a large finishing-gap
floor. Next-lap eligibility and probability are recalculated normally, including
counterattacks against the same car. Wear uses weighted pre/post dirty-air
strength, rounding total wear once. Physical age advances once, and background
delay is charged once. `following_effect` retains the starting-snapshot estimate;
actual pre/post effects are in the successful timing record, while the timing
breakdown and wear increment contain the applied totals.

Application is deliberately limited to one eligible pair with the third car
outside following range of both participants and no projected third-car order
conflict. Overlapping pairs and nearby third-car interactions remain unapplied
with explicit deferred reasons until 5.8. Phase 5.7 now applies isolated No Pass timing; deferred three-car branches
can still disagree with timing-based classification until 5.8.
The game controller's full branch-aware valuation remains in 5.11.

`passing_outcomes[*].successful_timing` logs the fraction, exit gap, pass clock,
raw/final gaps, pre/post effects and times, synchronization/clamp losses, and
wear. Applied successes set `applied_to_classification=True`. Proportional
segment physics and fixed post-pass exposure at the exit gap are documented
approximations, not corner-level simulation or calibrated telemetry.

Run `python -m full_race.passing_examples` for seeded two-lap environment runs.
With a 0.25-second starting gap and 0.20-second exit gap:

| Pass point | New leader clean-air advantage | Finishing gap |
| --- | ---: | ---: |
| 50% | 0.20 s/lap | 0.360 s |
| 60% | 0.20 s/lap | 0.328 s |
| 90% | 0.20 s/lap | 0.232 s |
| 50% | 0.80 s/lap | 0.660 s |
| 60% | 0.80 s/lap | 0.568 s |
| 90% | 0.80 s/lap | 0.292 s |

A second 90% example has the former leader choose Push against Conserve on the
next lap: counterpass probability 42.0%, seeded draw 0.103, successful pass back,
and a 0.237-second new finishing gap. No cooldown is imposed. All 291 tests pass,
including 13 focused successful-pass tests.

#### 5.7 Calculate the gap after a failed pass — Complete

Implemented in `full_race/failed_pass.py` and the shared isolated-pair resolution
path. An eligible No Pass branch now preserves the leader/follower order:

```text
projected_gap = starting_gap + follower_lap_time - leader_lap_time
raw_gap = projected_gap + failed_attack_time_loss
finishing_gap = max(minimum_failed_pass_gap_seconds, raw_gap)
blocking_delay = finishing_gap - raw_gap
```

The balanced profile charges a 0.10-second failed attempt and uses the existing
0.15-second minimum failed-pass separation. Add the attempt and blocking losses
only to the follower's `passing_timing_adjustment`. The leader's result is
unchanged. Baseline lap times already include tire degradation, pace, dirty-air
loss, automatic proximity benefit, and background delay; none are charged twice.
Existing pace-mode and dirty-air wear remain unchanged, with no extra failure
wear, energy cost, or defensive disturbance in this version. Each car advances
one lap and its physical tire age once.

Only eligible attempts selecting No Pass receive the loss. Outside-range,
controlled-lap, pit-participant, and no-opportunity cases receive none. The same
5.6 restrictions apply: exactly one eligible pair, a distant third car, and no
projected third-car order conflict. Otherwise retain unapplied diagnostics with
a deferred reason until 5.8. Set `PassingParameters.apply_failed_passes=False`
for diagnostic comparison; set both application flags false to reproduce 5.5.
Passing remains DISABLED by default. There is no cooldown: eligible cars can
attempt again on the next lap.

`PassingOutcome.failed_timing` logs projected gap, attempt loss, raw gap,
blocking delay, and finishing gap. Applied failures set
`applied_to_classification=True`; actual times and classification agree with
the selected branch. Probability selects the outcome, not the gap. The
strategic controller's full passing valuation remains assigned to 5.11.

Actual environment runs from `python -m full_race.passing_examples` use seed 2
and produce these eligible No Pass outcomes (draw 0.956):

| Projected gap | Attempt loss | Blocking delay | Finishing gap |
| ---: | ---: | ---: | ---: |
| 0.400 s | 0.100 s | 0.000 s | 0.500 s |
| 0.060 s | 0.100 s | 0.000 s | 0.160 s |
| -0.300 s | 0.100 s | 0.350 s | 0.150 s |

All 302 tests pass, including 11 focused failed-pass tests covering arithmetic,
order, unchanged wear/leader timing, traffic accounting, exclusions, deferred
three-car cases, diagnostic toggling, repeated attempts, and seeded replay.

#### 5.8 Resolve multiple-car interactions consistently — Complete

- Add a configurable defending time loss for an eligible failed passing
  battle, alongside the existing attacker failed-attempt loss. Begin with
  a synthetic balanced defending loss of 0.10 seconds. Both participants
  can therefore lose time relative to an uninvolved Third Car.
- Apply both battle losses before calculating the failed-pass gap:
  `raw_gap = start_gap + (follower_time + attacker_loss)
  - (leader_time + defending_loss)`. Then add only the blocking delay
  needed to preserve the configured minimum separation. Count existing
  pace, tire, following, and background effects once. Do not charge defending
  loss to a car merely because another car is within range; require a
  resolved eligible No Pass battle. Successful-pass timing remains the
  explicit split-lap branch unless a separate success cost is justified.
- Let uninvolved cars gain naturally through cumulative timing; do not add
  a special bonus to the Third Car. Recalculate its gap and following context
  as the fighting cars lose time. This adds time costs, not new wear costs.
- Normally evaluate only adjacent cars; a car cannot attack through another
  car directly ahead of it.
- Process interaction events in track order and update the ordering after
  every successful pass.
- If a pass puts the new first car immediately behind a third car, recalculate
  its gap without granting a second simultaneous pass unless the event model
  explicitly allows one.
- Ensure every car completes exactly one lap and occupies exactly one position
  after all interactions are resolved.
- Test three-car chains containing a successful pass, a failed pass, and a car
  that begins outside attack range.

Implemented in `full_race/field_interactions.py`. When passing and track
interactions are enabled on GREEN, the field now uses a shared split-lap
boundary and resolves adjacent battles from front to back. Each car can enter
one battle per lap, so three cars can have at most one resolved battle. A
front battle takes priority; its participants cannot attack or defend again
that lap. A suppressed overlapping attempt is logged as ALREADY_BATTLED and
consumes no random draw. A success immediately updates adjacency; the remaining
cars use that order for their post-event following exposure. No next-lap
cooldown is imposed.

Eligible failures add `failed_attack_time_loss` to the attacker and the new
`defending_time_loss` to the defender (balanced synthetic defaults: 0.10 seconds
each). Successful and ineligible pairs receive no defending loss. An unaffected
Third Car gains naturally because the fighting cars are slower. There is no
bonus or new battle-wear charge. Actual wear can change with post-event dirty
air, and total wear is rounded once after combining both segment exposures.

At the segment boundary and finish, projected on-track catches without a
selected pass become logged obstruction delays, rather than automatic position
changes. Passive separation uses the existing 0.01-second positive minimum;
a resolved No Pass pair uses the configured 0.15-second finishing minimum.
If a new leader catches the Third Car, delay both passing participants together
where necessary to preserve their exit gap and prevent a second pass. Pit
entrants keep their original transition and pit loss, and are excluded from
on-track queues, so pit-cycle position changes remain possible. VSC/SC and
disabled passing retain their prior execution paths.

`MultiCarLapResult.interaction_timings` logs every non-pitting car's pre/post
neighbor and following effects, total point adjustment, its point-obstruction
component, finishing obstruction, and actual wear. These are authoritative
records, not new opponent-private observations. `passing_timing_adjustment`
contains the actual synchronization, battle, and obstruction time costs.
`failed_timing.defending_loss` exposes the new loss. Its projected gap includes
the updated segment context and point queuing, but excludes the explicit
attacker-minus-defender battle costs; its blocking delay is the final minimum-
gap clamp. Background delay is prorated and charged once.

The shared segment boundary and constant post-segment following strength are
synthetic approximations. This replaces the isolated-pair guards of 5.6/5.7;
`PassingParameters.resolve_three_car_interactions=False` retains that legacy
isolated behavior (including its attacker-only failure cost) for regression
comparison. The default is true when passing is enabled; passing itself remains
DISABLED by default. Full strategic payoff integration remains in 5.11.

Run `python -m full_race.field_examples` for executable examples. In a failed
front battle, both participants lose 0.100 seconds relative to a zero-battle-
cost comparison, while the Third Car loses none and closes its leader gap from
4.000 to 3.900 seconds. A front success updates Third Car's neighbor and blocks
an overlapping attempt. A rear success can catch First Car but cannot pass
through it in the same lap. Existing `passing_examples` now uses the current
field model, so its failed-gap numbers supersede the historical 5.7 table.
All 316 tests pass, including 14 focused field tests and a 40-scenario invariant
sweep across gaps, pace differences, seeds, and passing-point fractions.

#### 5.9 Verify and report passing probabilities and outcomes — Complete

The probability calculation was already implemented in 5.5. This focused phase
adds inspection and verification without introducing another formula, changing
physics, tuning parameters, or changing controller decisions.

- `validate_passing_probabilities(config, lap)` checks the existing logistic
  mapping against the recorded score and threshold/scale, validates stochastic
  draw bounds and branch selection, validates deterministic threshold selection,
  and requires zero probability/no draw/no application for excluded pairs.
- `format_passing_lap(config, lap)` prints race-control state, mode/seed, starting
  order/gaps, eligibility/exclusion, score components, probability/draw/branch,
  applied versus diagnostic status, pass-point and gap details, attack/defending
  losses, point/final obstruction, actual wear, lap/cumulative time, and finishing
  order/gaps. These are authoritative reports, not expanded team observations.
- `verify_passing_replay(config, entries, starting_tires, history)` creates a
  fresh environment and re-executes recorded joint actions. Every lap field
  must match exactly, including random draws, branch outcomes, segment timing,
  wear, classification, and filtered observations. The verifier distinguishes a
  replayed prefix from a complete race and identifies the first mismatching lap
  field. It does not re-run controllers or change the original environment.
- Configuration, entrants, starting tires, and action history are passed in
  memory. Persistent/versioned JSON replay-artifact export is deferred; this
  phase does not claim cross-version serialization or controller-reasoning replay.
- Existing deterministic threshold mode remains available for mechanism tests;
  it is not a probability-weighted expected-value mode. Pure Pass/No Pass branch
  evaluation and weighted payoff integration belong to 5.11. Monte Carlo
  distributions remain in Phase 6.

Run `python -m full_race.passing_log_examples`. With synthetic defaults, one
logged attempt has score -0.120833, P(pass)=35.339%, and draw 0.236048: applied
Pass with a 0.328-second final gap. Its overlapping attempt is ALREADY_BATTLED
with no draw. Another has score +0.366667, P(pass)=86.216%, and draw 0.956034:
applied No Pass with both 0.100-second battle costs and a 0.150-second final
gap. Both two-lap runs verify exactly. Logs separate point obstruction from
final blocking so their costs are not confused.

All 326 tests pass, including 10 focused reporting/replay tests for corruption
detection, partial/full replay, diagnostic/disabled modes, deterministic versus
stochastic selection, background traffic, controlled out-laps, and no live-state
or random-stream mutation during reporting/verification.

#### 5.10 Compare synthetic track profiles and sensitivity — Complete

`full_race/passing_sensitivity.py` checks the existing suggested parameters;
no scoring coefficients, physics, policies, or eligibility rules were changed.
Historical fitting remains deferred until suitable data exists. Synthetic
profile validation is sufficient to proceed to 5.11; this is not telemetry
calibration.

The user suggested 30--50% successful passes among attempts as a provisional
race-design goal. The report labels this a reference band, not an established
realism requirement, a per-attempt probability clamp, or an observed race rate.
Only eligible attempts count: exclude NOT_ELIGIBLE and ALREADY_BATTLED. An
aggregate expectation depends on the mix of gaps, pace/tire advantages, and
tracks; observed rates require enough actual attempts in Phase 6.

The report compares balanced, attacker-friendly, and defender-friendly profiles
using identical synthetic cars/tires, Normal pace, a 0.25-second starting gap,
and a 0.20-second clean-air advantage. It also explicitly defines a uniform
reference grid: gaps 0.10/0.25/0.40 seconds crossed with advantages 0/0.20/0.40
seconds per lap (nine eligible cases per profile). Results are means of
probabilities, not sampled success frequencies:

| Profile | Baseline P(pass) | Reference-grid expected rate |
| --- | ---: | ---: |
| Balanced | 35.3% | 37.4% |
| Attacker-friendly | 68.9% | 66.1% |
| Defender-friendly | 19.9% | 22.9% |

The equal-weight mean across all 27 cases is 42.1%, but the illustrative weights
are not a claim about actual race exposure. The defender-friendly profile was subsequently adjusted at the user's request
to about 20% in the baseline matchup, not to fit the aggregate grid. Individual probabilities can appropriately
be above or below 30--50%.

One-factor sweeps cover starting gap, clean-air advantage, overtaking difficulty
(with other track factors fixed), and logistic scale. Executed timing sweeps
cover passing point and equal attacker/defender battle losses. Greater pace
advantage raises probability; greater difficulty lowers it. Larger logistic
scale moves probabilities toward 50%, raising below-half probabilities and
lowering above-half ones. Passing point and battle losses affect timing, not
passing probability, in the current model. Eligibility introduces an explicit
boundary jump: baseline P is 26.1% at 0.5 seconds and zero just outside range.
This behavior is reported, not silently changed.

Matched seeds 4, 2, and 31 compare actual outcomes and gaps on all profiles
(including both success and failure on each). Every two-lap executed example
is exactly replay-verified. The same first draw across profiles makes it clear
that a sampled failure alone does not imply a harder track. The uninvolved
Third Car gains naturally as equal battle losses increase.

Run `python -m full_race.passing_sensitivity`. All 335 tests pass, including
nine focused tests for directionality, unchanged defaults, no probability
clamping, explicit grid weighting, excluded-case denominators, matched draws,
replay agreement, passing-point separation, and both-car battle costs.
Large repeated-race evaluation remains in Phase 6; pure branch evaluation and
full strategic action selection remain in 5.11.

Defender-friendly follow-up adjustment: at the user's request, reduce its
maximum dirty-air loss from 0.45 to 0.245 seconds. With the default logistic
parameters, a 0.25-second gap and 0.20-second/lap clean-air advantage now give
19.9% passing probability (previously about 9%). Its reference-grid expected
rate is 22.9%. The other profiles and score mapping are unchanged. This is a
synthetic scenario-specific design adjustment, not a fixed 20% chance for all
attempts or telemetry calibration.

#### 5.11 Complete the game-theory strategy controller — Complete

Integrate the verified environment mechanics into a complete game-theory
pit-strategy baseline before Phase 6 evaluates repeated races and Phase 7
compares independent AI agents with it. Extend the existing Phase 3 sequential
controller and Phase 5.4 traffic valuation rather than building a separate
decision model. Historical telemetry calibration in 5.10 is not a prerequisite;
documented synthetic track profiles are sufficient for this integration.

- Recalculate the payoff table each lap from the team's permitted observation.
  Use exact own-car effective wear and documented public estimates for rivals;
  never read hidden opponent state, future incidents, or random outcomes.
- Enumerate legal pit/stay-out and Conserve/Normal/Push alternatives, subject
  to the configured pace modes and tire inventory. Keep the existing protocol:
  pace choices are private and simultaneous, followed by sequential pit
  commitments with the public reaction-time visibility rule. Specify opponent
  pace beliefs and the pace-selection solution method before implementation;
  backward induction alone does not resolve simultaneous hidden pace choices.
- Evaluate joint actions using current tire state, authoritative lap physics,
  pit loss, replacement-tire warm-up, public race-control information,
  explicit-car following/proximity effects, background traffic, and the
  successful/failed passing branches implemented in 5.5--5.9.
- Add a pure branch evaluator that reuses the field resolver for Pass/No Pass
  timing and overlapping-battle priority without consuming the live random
  stream. This probability-weighted evaluation is distinct from the existing
  deterministic score-threshold sampling mode.
- Weight stochastic branches to calculate expected finishing position and
  expected race time separately. Select actions lexicographically: prefer
  lower expected finishing position, then lower expected time, with stable
  tie-breaking. Preserve the distinct shortest-time objective of the
  independent race-control-adaptive baseline.
- Retain the documented short-horizon traffic-time estimate and clean-air
  Bellman continuation. Detailed future traffic-wear prediction is deferred;
  accumulated wear and existing pace-mode wear mechanics remain included.
  State the forecast horizon and assumptions explicitly and count each
  timing or traffic cost once.
- Log candidate actions, modeled rival responses, chance-branch probabilities,
  expected positions and times, selected action, and its explanation so pit
  timing, compound, and pace decisions can be compared with AI decisions.
- Validate payoff arithmetic and action selection against independently
  enumerated small games, including pit/stay-out tradeoffs, pace tradeoffs,
  traffic risk, race-control changes, passing outcomes, and hidden commitments.

Completion requires a legal, reproducible controller that actively evaluates
pit and pace alternatives each lap, selects actions under the declared game
and information rules, and exposes auditable payoff tables. Its output is the
game-theory baseline used in Phases 6 and 7, with approximation limits recorded.

Implemented as `GameTheoryTeamController`, with three independent instances
sharing only the environment's permitted observation/action interface. The
legacy `SequentialGameTheoryController` remains available for historical
Phase 3 comparisons; `--three-car-game` now uses the completed team controller.
Starting tires still come from each team's independent pre-race DP plan.

Each team chooses its own minimum-cost action, comparing expected finishing
position first, then expected total race time. Pace is a private best response
to a declared fixed opponent-pace belief (Normal by default), followed by a
sequential pit decision. This is a belief-based baseline, not a full Nash
solution. Rival decision policies use public-only estimates, including an
own-team public projection rather than the team's exact private wear or pace.
Observed rivals are estimated at Normal stint wear and neutral performance;
own performance/wear are exact for the team's own payoff calculation.

Visible earlier pit commitments are held fixed. Hidden commitments use an
independent legally finishable DP-action belief; teams still evaluate every
own legal alternative rather than simply executing their base plan. Modeled
rival responses use only the commitments visible under the reaction-time rule.
Actions with no legal compound/inventory finish are excluded. Equal payoffs
use stable action ordering and numerical tie tolerances (12 decimals for
position, 9 for time).

`JointActionEvaluator` enumerates pending/new background traffic and reachable
Pass/No Pass branches without consuming any RNG. It calls the same transitions,
field resolver, and shared Safety Car compression as execution. Branching respects
front-to-back priority and one battle per car. Forecast records are explicitly
unsampled (no draw); they are not actual passing logs. Expected positions are
weighted across branch finish orders, separately from expected times.

The horizon is one authoritative current lap plus one next-GREEN-lap traffic-
time correction; remaining values come from existing clean-air/public-belief
race-control continuation solvers. Current accumulated and predicted current-lap
wear are included. Future traffic wear and repeated future battles are deferred.
Race-control continuation time is an expectation under public beliefs; sorting
these continuation-valued branch times approximates finishing position rather
than rolling out every future race-control outcome. Hidden scripted incidents,
seeds/draws, rivals' private pace, inventory, and wear are never read from the
live environment. Pure solver caches may change, not race state or random streams.

`payoff_history` stores both decision stages, exact-own/estimated-rival state,
pace belief, assumed hidden earlier actions, visible commitments, candidates,
modeled responses, branch probabilities/timing, and selected action. Formatting
is available through `format_team_payoffs`. Run:

```bash
python -m full_race.game_team_examples
python -m full_race --three-car-game
python -m unittest tests.test_full_race_game_team
```

The synthetic eight-lap all-pace example completes legally with traffic,
passing, and a public VSC. All teams independently choose to pit on lap 4;
final gaps are 1.333 and 2.219 seconds. The existing 61-lap default scenario
also completes with the new controller (its historical config enables Normal
pace only and disables traffic/passing). All 349 tests pass, including 14
focused strategic tests: independent small-game enumeration, exact physical
Pass/No Pass branch comparisons, probability weighting, Conserve/Push tradeoffs,
private-information invariance, controlled physics, and seeded full-race replay.

#### 5.12 Phase 5 completion gate — Complete

Phase 5 is complete when a faster car can catch without automatically passing,
close following compromises pace and effective tire wear, the automatic
proximity benefit combines consistently with dirty air and selected pace, track characteristics can favor either the
following or leading car, successful and failed pass branches produce
order-consistent end-of-lap gaps, multi-car ordering remains valid, failed
attempts have consequences, and seeded pass outcomes are reproducible. The
integrated 5.11 controller must also evaluate pit and pace alternatives through
auditable payoff tables and select legal actions under its declared objective
and information constraints.

The gate is executable:

```bash
python -m full_race --validate-phase-5
```

`full_race/phase_five_validation.py` runs seven complete three-team races:
balanced GREEN, VSC with hidden commitments, Safety Car with fully visible
commitments, defender-friendly VSC, Push-favored and Conserve-favored tradeoffs,
and the existing 61-lap default regression. These total 97 racing laps and
582 pace/pit team decisions per first run. Every scenario also runs again with
fresh controllers, requiring identical race results and payoff histories.
Independent replay re-executes the recorded actions exactly in another fresh
environment. The 61-lap default keeps its historical Normal-only, interaction-
disabled setup; the short scenarios exercise enabled traffic, passing, all
pace modes, and public race control.

Audits require three independent team instances, legal finishes and submitted
actions, exactly one pace/pit stage per car per lap, minimum lexicographic
expected cost, chance weights summing to one, independently recomputed weighted
positions/times, and unsampled forecast branches. They verify own exact wear,
declared public Normal-stint rival estimates, visible commitments and hidden
prior assumptions, actual execution of chosen actions, timing/classification/gap
consistency, and one battle per car per lap. The objective remains expected
finishing position first and expected total race time second; gap is reported
as a race outcome, not substituted into the objective.

Five explicit physics probes cover both-car failed-battle losses and natural
Third Car gain, front-pass adjacency and overlapping-attempt suppression,
rear-pass order without a second pass, out-of-range catching without an
automatic pass, and track-profile probability directionality. Reports show
scenario counts, alternatives/chance branches, hidden assumptions, selected
pace modes, final order and gaps, and replay results. Violations raise
`PhaseFiveValidationError`; no success report is returned for a failed audit.

All 355 tests pass, including six gate tests exercising the complete suite,
CLI exclusivity, and deliberate corruption of action selection, weighted
payoffs, hidden-commitment assumptions, and actual lap timing. This gate
validates the documented finite-horizon belief-based baseline; it does not
claim a Nash solution, calibrated realism, or Monte Carlo performance evidence.
Phase 6.1 is next.

### Phase 6: Stochastic evaluation

#### 6.1 Create seeded random-event infrastructure — Complete

Validated in the shared research environment with bytecode writes disabled:
all 359 tests pass. The 42/42/43 example completes exact eight-lap action
replays; repeated seed 42 also reproduces full results and team payoff histories.
Seeds 42 and 43 produce the same final gaps in this example; different seeds
need not produce different classifications or gaps.

`FullRaceConfig.race_seed` selects SHA-256 v1 named seed derivation for race
control, passing, and background traffic. Results retain immutable seed metadata.
Without a master seed, existing explicit seeds retain their previous behavior.
Nonzero individual overrides conflict with master mode; default zero fields are
treated as unspecified. Seeds stay outside team observations. Named future
streams can be derived without changing existing ones.

Run `python -B -m full_race.seed_examples` in the research environment for
42/42/43 fresh-team runs and exact recorded-action replay. Exact reproduction
requires the same configuration, initial conditions, actions/controller behavior,
and compatible runtime, in addition to the seed. Matched seeds preserve race
control across strategies; action-dependent traffic and passing draws can differ.

- Use one explicit race seed.
- Separate random streams for race control, crashes, and passing if practical.
- Store seeds in every result for exact replay.

#### 6.2 Add event distributions — Complete

Generic per-GREEN-transition defaults are VSC 1%, SC 1.5%, GREEN 97.5%.
They are historically informed assumptions, not fitted circuit hazards. Official
F1 2025 previews report race-level SC/VSC probabilities of 38%/25% for
[Barcelona](https://www.formula1.com/en/latest/article/need-to-know-the-most-critically%20important-facts-stats-and-trivia-ahead-of-the-2025-spanish-grand-prix.6dA4j0iVu2SKmHc3paUCNi)
and 63%/50% for
[Bahrain](https://www.formula1.com/en/latest/article/need-to-know-the-most-important-facts-stats-and-trivia-ahead-of-the-2025-bahrain-grand-prix.2UBRH78pLhBrYbZoChAvHZ).
These race-level figures do not directly identify per-lap hazards.

`MarkovRaceControlParameters.from_duration_distributions` converts finite duration
PMFs into conditional survival probabilities used by both runtime and forecasts.
Synthetic VSC durations are 1/2 laps with probabilities 70%/30%; SC durations
are 1/2/3/4 laps with probabilities 10%/40%/35%/15%. Generic defaults disable
escalation; distribution-based `RaceControlProfile` validates bounded durations
and no escalation. Custom named profiles accept circuit-specific rates and
provenance; no empirically fitted named-circuit presets are claimed.

Only GREEN transitions start new events. Controlled periods return to GREEN;
lap 1 starts GREEN, and events extending beyond the finish are censored.
The existing final-controlled-lap announcement remains. Legacy explicitly
configured Markov escalation is still supported outside distribution profiles.
Scripted timelines retain their existing execution behavior. MARKOV strategy
continuations now include future event starts, using the same public parameters;
scripted forecasts retain their previous approximation. This expands the
Markov solver state space and may increase cost on long races.

Run `python -B -m full_race.event_examples` in research. Seeds 42/42 reproduce
exactly; 43/44/45 demonstrate varied event histories. In 2,000 61-lap timelines,
114,029 eligible GREEN transitions yielded VSC 1.006% and SC 1.582% starts.
Completed-duration counts exclude events censored at the race finish and are
diagnostic rather than unbiased duration estimates. Regression suite: 362 tests
passed, followed by all four distribution tests including an additional future-
event forecast test. No dependencies were installed.

- Add circuit-specific VSC and Safety Car occurrence rates.
- Add duration distributions.
- Prevent logically incompatible simultaneous events.

#### 6.3 Add crash and retirement risk — Complete (exogenous all-cause model)

Opt-in `CarEntry.retirement_risk` presets use
[2024 constructor retirements](https://gpracingstats.com/seasons/2024-world-championship/constructor-stats/):
Red Bull 6/48 car starts (12.5%), Mercedes 4/48 (8.33%), Ferrari 4/48 (8.33%).
These one-season all-cause proportions include accidents and mechanical failures;
they are not crash-only estimates or the probability either of two cars retires.
Late-retirement/classification counting conventions differ across providers.
For race length L and risk R, each active lap uses `1-(1-R)**(1/L)`, including
controlled laps. Short examples compress full-race risk into their shorter length.
Default risk is zero, preserving existing scenarios.

A separate master-derived retirement stream has stable per-car child streams.
Final results and shared laps retain probabilities/draws and retirement flags.
The resolved lap completes, then retirement is announced before next decisions,
including possible final-lap DNF. Retired state/time/history freeze, legal
actions become empty, and the runner never requests another pace or pit choice.
DNF is explicit and distinct from tyre-rule legality. Active cars rank ahead of
retirees; retirees rank by completed laps, elapsed time, previous order, then ID.
Retiree leader gaps are infinite and neighbor gaps absent. All-DNF ends early.

Remaining-field physics, passing, SC compression and the integrated game-theory
baseline support zero/one/two survivors. Its payoff forecasts exclude already
retired rivals but remain conditional on future survival: exogenous DNF risk
does not make Push riskier. Historical controllers remain available; the
integrated game-theory baseline is the tested adaptive controller after DNF.
No modeled retirement triggers an extra VSC/SC: the independent 6.2 process
continues to represent full-field neutralizations. Risk-dependent decisions and
incident-triggered neutralizations remain deferred.

`python -B -m full_race.retirement_examples` runs seeds 0–5 over eight laps.
Seed 2 retires Ferrari on lap 6: 12 decision stages, none on laps 7–8;
the others complete 16 stages. All 371 tests pass, including eight retirement
tests covering late seeded DNF replay and SC with one survivor.
Research interpreter only; no package installation.

- Begin with exogenous seeded crash probabilities.
- Later condition risk on worn tires, close racing, weather, and pace mode.
- Define whether an incident triggers VSC or Safety Car.

#### 6.4 Add uncertain physics — Complete

`PhysicsUncertaintyParameters` is opt-in on `FullRaceConfig`. Uniform factors
are sampled once per identity at reset, then held fixed: degradation multiplier
[0.95,1.05], replacement warm-up multiplier [0.90,1.10], clean-air additive
pace offset [-0.10,+0.10] seconds/lap. Ranges are synthetic experimental
settings, not fitted distributions. Multipliers compose with nominal car
multipliers; the pace offset adds to nominal pace. Degradation changes the
time penalty at existing wear, not wear accumulation. Initial tyres remain
warm under existing rules. Controlled-lap timing retains its existing physics.

The independent physics seed derives stable identity/factor child streams;
adding samples or changing entry order does not consume other event streams.
Without a master seed, the explicit compatibility physics seed is zero.
Single-car and multi-car environments use actual sampled performance throughout
lap transitions and passing assessments. Both result types retain private
sample metadata, and shared results list all samples, including retired cars.
Configuration, entries/nominal performance and actions remain required for replay.

Teams receive their usual exact wear and public lap timing, know the configured
ranges, and continue evaluating actions with nominal physics. Actual samples
are absent from their observation contract. There is no automatic estimation
or distribution-integrated payoff solver. Disabled mode produces no samples and
preserves nominal execution; constant retirement risk remains independent.

Run `python -B -m full_race.uncertainty_examples` in research for seeds42/42/43,
printed factors/times, fresh-team equality and complete eight-lap action replay.
Seed42 car1: degradation1.01693, warmup0.96859, pace+0.08661s/lap,
total839.412s; seed43 car1 total838.506s. These totals include adaptive strategy
and interaction effects and do not isolate a causal contribution of one factor.
All 377 tests passed in research; all six uncertainty tests also passed after
adding explicit replacement-warm-up and actual passing-score assertions.

- Sample degradation, warm-up, and pace within configured ranges.
- Distinguish what teams know from the environment's true sampled values.

#### 6.5 Build the Monte Carlo runner — Complete

Agreed primary comparison: identical nominal clean-air pace, degradation and
warm-up multipliers, shared compound-specific tyre models/inventory, equal
retirement risk and disabled physics uncertainty. Compound models still differ
between Soft/Medium/Hard; all cars have the same model for a given compound.
Controllers remain free to choose pace, pit and tyres. Do not impose different
starting compounds by grid slot. `full_race.equal_car_examples` is the preliminary
eight-lap three-game-team check using the same best nominal starting plan for
all cars, different initial gaps, and exact replay. Historical examples retain
their deliberate Soft/Medium/Hard assignments. The Monte Carlo runner itself
is now implemented in `full_race.monte_carlo`. Robustness experiments can enable matched-seed
physics variation and rotate controller assignments over car identities.

`BatchExperiment` validates seeds, three unique identities, supported assignments
and equal nominal performance/retirement risk. Default experiment uses the
eight-lap synthetic config, Markov race control instead of scripted VSC, seeded
passing/background traffic, uncertainty off, and zero/equal retirement risk.
The six permutations of game/fixed/reactive each put every controller in every
grid slot twice per seed. Homogeneous triple-controller matchups also work.
All receive the same best nominal starting plan and compound inventory; actual
starting positions, identity-specific seeds and physical profiles remain fixed
while controller assignments rotate.

`run_batch` returns immutable in-memory `BatchResult`/`BatchRace` records with
actual seeded config, entries, starting tires, executed decisions, full shared
laps, game payoff tables, final results, replay flag, errors and runtime. Fresh
controllers/environments are instantiated each race; only immutable nominal
plans/windows are reused. Runtime is excluded from replay equality. Setup errors
raise before a batch runs; execution errors remain explicit per-race failures
with available partial evidence. No failed run enters summary metrics silently:
the report states its successful-run denominator and lists every failure.

The fixed baseline explicitly uses `strict_wear=False`: keep its scheduled
compound/pace/pit actions, validating physical tire state and legality while
accepting exogenous wear differences. Historical strict behavior remains the
default. Reactive controllers ignore retired rivals when considering undercuts.
All completed runs are action-replayed by default and checked for post-DNF
decisions. Failing legality/replay audits become recorded race failures.

Summary reports successful-run car starts, legal wins, DNF rate, average
classified position including DNFs and mean total time among non-retirees.
Total times include configured initial timing offsets. Illegal finishes are
recorded as errors; all-DNF races are counted separately and never award a win.
Detailed distributions/confidence intervals remain 6.6. Matched seeds preserve
exogenous race-control/physics/retirement streams, but passing/background-traffic
draw sequences can diverge when strategies change opportunities.

Commands: `python -B -m full_race.monte_carlo --seeds 1` for six races;
`--seeds 10` for 60. Default length is eight laps; `--laps` is configurable.
Six-race timing check passed, approximately 8–9 seconds/race. All 384 tests
pass, including seven batch tests covering repeatability, rotations, independent
summary arithmetic, all-DNF, matched physics, homogeneous matchups and retained
failures. Long 61-lap batch performance is not yet established; the full Markov
continuation state space can be expensive. No large 61-lap batch was launched.

The complete default demonstration passed: seeds0–9 x six assignments =60
eight-lap full races (480 laps), no failures, every run action-replayed exactly.
Each controller had60carstarts and20wins. Mean classified position: game2.067,
fixed1.967, reactive1.967; mean total time:811.427s,811.339s,811.339s respectively.
DNF rates are zero because this primary demonstration disables retirement risk.
These ten matched seed groups are not60independent seed samples and do not
establish a significant strategy ranking; paired/grouped analysis remains6.6.

- Run the same controller matchup across many seeds.
- Evaluate the completed 5.11 game-theory baseline alongside fixed-plan and
  rule-based controllers, using matched race seeds and shared configurations.
- Execute matchups in both favorable and unfavorable starting orders.
- Aggregate results without losing individual-race logs.

#### 6.6 Full-race dynamics validation and strategy evaluation — Complete for declared model

Implemented and executed in `full_race.phase_six_evaluation`,
`evaluation_report`, `evaluation_profile`, `evaluation_summary` and
`verify_phase_six_evidence.py`. Evidence is saved under `reports/phase6_6`.
Read `gate.json` for execution status; a RUNNING or INCOMPLETE status must not
be treated as completion. The saved-evidence gate passed: 158 complete 61-lap
races (9,638 racing laps), comprising one feasibility run, ten six-assignment
scripted scenario groups, 72 stochastic races, 24 robustness races, and one
counterfactual. Every saved race was reloaded from tagged JSON/gzip, independently
audited against physics/wear/decision invariants, statistically recomputed and
action-replayed exactly. No race failures or saved-evidence audit errors.
All 391 regression tests and twelve invariant-matrix rows passed.

Stochastic coverage (counts include six assignment repetitions): 54 VSC starts,
30 SC starts, 768 eligible pass attempts (104 successes, 664 failures), 4,478
dirty-air car-laps, 30 resolved traffic delays and all three selected pace modes.
The 12 unique stochastic seed timelines include two entirely GREEN timelines.
Robustness enables identity-matched physics and equal 10% synthetic all-cause
retirement risk: 12 recorded retirements across the 24 assignment races, with
no post-DNF decisions. The short invariant tests separately guarantee one/two/
all-retiree branches and reduced-field SC behavior.

Observed stochastic wins: game18/72, fixed27/72, reactive27/72; mean positions
2.333/1.833/1.833. The paired game-minus-fixed mean-position difference is0.5,
with a seed-grouped 95% percentile bootstrap interval[-0.25,1.167], so this small
sample does not establish a general ranking. A diagnostic seed1/car1 replacement
finishes P1 under the fixed plan versus actual game P3; payoff alternatives and
realized rival-pace mismatches are saved, without claiming a unique causal
explanation. Parameters were not tuned to make game-theory win.

Read `reports/phase6_6/summary.md`, `coverage_matrix.json`,
`saved_evidence_audit.json`, `decision_diagnosis.json`, and the complete
`sample_race_lap_by_lap.md`. The latter selects a multiple-neutralization race
with actual passing, and prints all61laps, actions, tyre age/wear, times, gaps,
following/traffic and battle evidence. Runtime profile: approximately3.74s
unprofiled feasibility execution; dedicated profiling measured11.82s including
overhead and peakRSS about495MB. The complete suite took about767s. No packages
were installed; research interpreter only, bytecode writing disabled.

The unrestricted 61-lap Markov forecast exceeded a 120-second initial budget
before completing lap1. Exact cache reduction and a scalar GREEN Bellman
kernel remove redundant physical-age state and dataclass traversal overhead;
values/actions are tested against the original solver, without rounding wear
or disabling physics. The executable evaluation additionally declares
`markov_forecast_laps=1`: one future-lap opportunity for new neutralization
starts, followed by an exact deterministic GREEN tyre/pace/pit continuation.
Already active controlled periods are modeled to their public end. Actual
events, physics and all three pace actions continue across every lap. Default
`None` preserves unrestricted event forecasts; this practical horizon is a
modeling limitation, not a claim of full-horizon stochastic optimality.

Full-distance experiments use the documented 61-lap scenario's tyre curves,
pit loss and fuel inputs with interactions/all pace modes enabled, rather than
extrapolating eight-lap demonstration tyre curves. The other interaction and
event parameters remain synthetic. This is a different evaluation configuration
from the preliminary eight-lap demonstration, so their rankings are not a
controlled comparison of race length alone.

This is required before Phase 7. Phase 6.5 implemented the experiment runner
and demonstrated eight-lap integration; it did not establish full-race scenario
coverage, practical 61-lap runtime, or controller superiority. SC/VSC sampling
was enabled in that demonstration, but actual event coverage was not reported.
Passing an eight-lap batch alone is insufficient for this completion gate.

**6.6.1 Establish full-race feasibility.** Run a complete 61-lap mixed-controller
race with enabled interactions and all three pace modes. Measure preparation,
decision and total runtime, memory where practical, and replay cost. Investigate
and fix correctness/performance problems before increasing batch size. Do not
substitute the historical Normal-only, interaction-disabled 61-lap regression
for this integrated test. Retain a reproducible configuration and race evidence.

**6.6.2 Build an explicit dynamics coverage matrix.** Use controlled setups and
scripted event schedules to guarantee relevant branches, followed by full-race
integration scenarios. Random sampling alone must not certify branch coverage.
For every row, report configuration, seed, triggering lap/pair, expected
invariant, actual evidence and PASS/FAIL. Record deliberate disabled settings.
Cover the following implemented behaviors, including combinations:

| Dynamics | Required scenarios and evidence |
|---|---|
| Clean-air pace and wear | Isolated cars/outside following range; fuel burn; compound pace; physical age versus effective wear; compound-specific degradation; Normal/Push/Conserve timing and wear tradeoffs. Compare recorded components with the shared physics formulas. |
| Dirty air | Within/outside following threshold and threshold boundaries; directly-ahead-only effects; added time and effective wear; accumulated wear affecting subsequent laps; no following loss in clean air or inappropriate controlled states. |
| Automatic proximity benefit | Within/outside 0.5s and exact boundary; consistent combination with dirty air and pace; no separate Attack decision or extra attack wear. |
| Catching and overtaking | Catching from outside eligibility without an automatic pass; eligible/ineligible pairs; score/logistic probability arithmetic; seeded successful and failed passes; pit/controlled-state exclusions. |
| Pass timing and defence | Early/late representative pass points; exit and finishing gaps from post-pass timing; failed attacker AND defender losses; blocking/queueing; next-lap counterpass eligibility without a cooldown. |
| Three-car interactions | Front-pair and rear-pair battles; changed adjacency and following exposure; overlapping-attempt suppression; one battle per car per lap; third car's natural gain; no silent crossover or second pass through the leader; stable tie handling and nonnegative active gaps. |
| Pit strategy and tyres | Stay-out versus pit; old-tyre in-lap loss; new tyres begin next lap; replacement warm-up versus initially warm tyres; inventory/compound/stop legality; no consecutive same-compound pit; legal finishing strategies across the complete race. |
| Background pit traffic | Probability-zero/one branch checks and seeded intermediate chance; additive time alongside explicit dirty air; one applicable GREEN out-lap only; cancellation on controlled out-lap; no invented traffic wear or double charge. |
| Race control | GREEN-only; early/middle/late VSC and SC; short/long configured durations; multiple separated neutralizations; events near/through finish; final-controlled-lap announcements and SC restart; pit-loss/wear adjustments, disabled on-track passing and SC field compression. No overlapping events or profile escalation. |
| Retirements | No DNF; early/middle/late DNF; one/two/all retirees; retired histories/timing freeze and no later pace/pit requests; reduced-field physics/passing/SC handling; classification and all-DNF termination; no extra retirement-triggered neutralization under the current model. |
| Uncertain physics | Disabled-mode equivalence; enabled race-constant pace/degradation/warm-up factors; correct composition with nominal physics and timing; unchanged wear rules; hidden samples and nominal team forecasts; exact replay and matched identity samples. |
| Team decision protocol | Independent team state; own exact wear and public rival estimates; simultaneous private pace then sequential pit visibility; hidden commitments estimated without leakage; selected actions minimize the declared lexicographic forecast cost and are actually executed. |
| Randomness and replay | Repeated seeds reproduce actions/results/payoffs; recorded-action replay reproduces all lap fields; independent stream behavior; same exogenous conditions under controller rotation where applicable, acknowledging action-dependent passing/traffic draw divergence. |

Short deterministic probes are appropriate for specific boundaries, but must be
complemented by 61-lap integrated races showing persistent wear, repeated
decisions, multiple stints and event interactions. Include representative
combinations such as dirty-air wear followed by a pass/pit, a battle slowing
both cars while the third closes, pit re-entry behind an explicit rival plus
background traffic, VSC/SC during pit windows, and SC after a retirement.
This covers defined model branches, not every mathematically possible seed or
event combination. Deferred mechanics (weather, damage, risk-dependent crashes,
incident-triggered neutralizations, learning hidden physics) are not silently
treated as implemented or tested.

**6.6.3 Run fair scenario comparisons.** Keep identical nominal pace,
degradation, warm-up and inventory, equal retirement risk, and the same starting
tyre-selection rules. Rotate all six controller assignments in each explicit
GREEN/VSC/SC scenario; use equal disabled uncertainty/risk for the primary
comparison. Separately evaluate robustness with equal nonzero retirement risk
and matched physics uncertainty. Preserve car identities and their sampled
conditions across rotations. Scripted events guarantee coverage but must not
be disclosed to teams; label the existing scripted forecast approximation.

**6.6.4 Run stochastic full-race batches and count observed coverage.** Use the
configured historically informed event probabilities rather than forcing
events in the representative random batch. Choose and document seed count
after the timing pilot; no arbitrary claim that ten seeds are sufficient.
Report distinct seeds, assignments, completed/failed races, SC/VSC starts and
laps, GREEN-only races, passing attempts/successes/failures/exclusions, following
exposure, pit traffic and retirements. Distinguish unique exogenous seed
timelines from repeated assignment runs. Missing coverage requires explicit
scenario tests, not an assertion that enabling a feature exercised it.

**6.6.5 Analyze distributions with transparent denominators.** Report wins/win
rate, complete position counts and mean finish, finisher time and gap-to-leader
distributions, variance and DNF/illegal-finish/failure rates. Define conditional
finisher metrics and treatment of all-DNF races; never average infinite DNF gaps
as ordinary times. Compare expected time with probability of winning. Use
paired comparisons and confidence intervals/resampling grouped by seed, keeping
all assignment rotations together; 60 races from ten seeds are not 60
independent samples. Display per-scenario results alongside aggregates, and
state uncertainty and sample-size limitations.

**6.6.6 Diagnose controller behavior before interpreting rankings.** Trace cases
where game-theory loses position or time relative to the fixed-plan baseline.
Compare its payoff rows, selected action, opponent pace assumptions, realized
physics/events and fixed-plan counterfactual under a declared matched-randomness
rule. Separate forecast approximation, limited interaction horizon, stochastic
variation and implementation errors. Do not tune parameters merely to make the
game controller win. Correct bugs and rerun affected evaluations; preserve
honest negative results and document known modeling limitations.

#### Phase 6 completion gate

Phase 6 is complete only when the integrated 61-lap feasibility run succeeds,
the explicit dynamics coverage matrix has reproducible passing evidence,
full-race scenario comparisons and stochastic batches have documented observed
coverage, all runs retain their evidence/errors, exact replays pass, and summary
metrics/seed-grouped uncertainty calculations match individual records.
Required checks include no post-DNF decisions, legal actions/finishes, valid
order/gaps, consistent wear/timing and permitted team information boundaries.
Outstanding failures or performance blockers must be resolved or reported as
incomplete; unavailable branches cannot be marked covered. Strategy superiority
is not a completion requirement. Do not start Phase 7 as though the environment
and baseline evaluation were complete until this gate is satisfied.

### Phase 7: Independent AI agents

#### 7.1 Pi integration foundation and offline smoke tests — Complete

- The assignment requires at least two separately instantiated Pi-controlled
  agents, with each agent restricted to its permitted information.
- The project will use three Pi-controlled team agents through the same
  observation/action contract as every baseline controller.
- No fine-tuning is planned. The proposal budgets at most 24 matched 61-lap Pi
  races: 4,536 calls, approximately 4.6 million input tokens, and 0.6 million
  output tokens under explicit per-call caps.
- The October 27 proposal requires no prototype or model calls; Pi integration
  remains a final-project implementation phase.

Practical foundation implemented in `full_race/agent_contract.py`,
`full_race/agent_controller.py` and `full_race/agent_smoke.py`:

- Explicit project provider/model `openai/gpt-6-luna`; global Pi settings remain
  unchanged. Phase 7.1 has no live transport implementation. Paid/unknown
  transports are blocked before dispatch; API cost for these tests is $0.
- Three neutral mock-controller instances have separate private histories and
  transports. Requests contain only scoped own/public observations and at most
  two recent own actions. No credential, environment seed, opponent private
  wear/plan or filesystem/tool interface is provided.
- Strict starting-tire, pace and pit JSON responses; duplicate/extra fields,
  malformed responses, illegal actions and excessive output are rejected.
- Private simultaneous pace and the existing pairwise 2-second pit visibility
  rule use the normal environment runner. Pit output cannot change committed pace.
- Bounded requests, responses and call count; deadline handling; no retries.
  Deterministic fallback uses the existing race-control-aware planner from actual
  own state, with legal-finish filtering. It does not invoke a model or recommend
  actions in the agent's prompt.
- Two six-lap smoke cases (valid/fault-injected) each complete 39 decisions
  across three teams, finish legally, replay exactly, and reproduce with fresh
  controllers. Fault case records three fallbacks. Socket connections are
  forbidden during smoke; attempts and API requests are zero.
- Installed Pi SDK separately creates three tool-free, extension-free in-memory
  sessions without project discovery or network requests. The simulator smoke
  uses mock transport, not live Pi-generated racing decisions.

Run in the existing `pi_agent` environment, without installation:

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_smoke
/Users/emilysmart/miniforge3/envs/pi_agent/bin/node scripts/pi_preflight.mjs
```

Evidence: [smoke report](reports/phase7_1/smoke_report.json),
[normal decisions](reports/phase7_1/valid_decisions.json),
[fault decisions](reports/phase7_1/faults_decisions.json).
All 409 regression tests pass in `pi_agent`; see the
[completion record](reports/phase7_1/completion.json) and
[test log](reports/phase7_1_regression_tests.log).
The earlier authorized live connectivity test is historical evidence only.
Before **every new paid task**, present its planned calls, estimated cost and
spending limits, and wait for explicit user permission. Do not infer permission
from approval of local implementation or a previous paid test.

#### 7.2 Agent contract and offline Pi SDK bridge — Complete (offline)

Implemented the versioned `pi-agent-v1` contract and checked-in
[schemas](schemas/pi_agent_v1.json). START includes own inventory, public grid,
race rules, nominal physics and public control beliefs, never event schedules
or execution seeds. PACE contains scoped own/public observations without current
pit commitments. PIT includes committed own pace and only permitted earlier
commitments. Context reserves explicit identity/personality/plan/memory/payoff
fields; the latter four remain null until their later implementation phases.
The host rejects extra response fields, pace changes at PIT, private rival fields,
identity mismatches and commitments hidden by the actual pairwise gap threshold.

`full_race/pi_transport.py` sends bounded JSONL to
`scripts/pi_agent_bridge.mjs`, using the installed SDK in `pi_agent` with a
fake provider, no user credentials, tools, extensions or discovered project
context. There is one isolated worker per team and a fresh in-memory Pi
conversation per call. Process deadlines kill stalled workers; subsequent calls
can restart safely. Responses are checked for request/team identity and size.
The fake SDK provider validates one user request per session and the output cap;
network connections are blocked on both Python and Node sides.

`full_race/agent_budget.py` generates run-specific hashed spending manifests:
model, stage call count, expected/max tokens, expected/max token cost, timeout
and retry/compaction settings. The example is explicitly NOT APPROVED and
does not dispatch anything. No live backend is enabled, and a manifest, flag,
environment variable or model response cannot grant user permission. Before
future paid work, show the exact manifest/estimate, obtain fresh explicit user
approval, recheck pricing, and implement/enable the bounded live path separately.

Offline gate evidence: [SDK bridge smoke report](reports/phase7_2/smoke_report.json),
[valid decisions](reports/phase7_2/valid_decisions.json),
[fault decisions](reports/phase7_2/faults_decisions.json),
[example unapproved manifest](reports/phase7_2/spending_manifest_example.json).
Both six-lap, three-team cases (39 decisions each) finish legally, replay exact
actions, and reproduce with fresh controllers. Normal case has no fallbacks;
malformed/illegal/timeout case has three. Additional tests cover provider errors,
identity spoofing, budget constraints, stage privacy and worker recovery.
All of this work uses zero API requests and costs $0 in API usage.
All 417 regression tests pass in `pi_agent`; see the
[completion record](reports/phase7_2/completion.json) and
[test log](reports/phase7_2_regression_tests.log).

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.pi_bridge_smoke
```

Preflight verified on 2026-11-25 in the existing `pi_agent` environment:
400 simulator tests pass; installed Pi 1.6.0 SDK creates three separate
in-memory sessions with tools, extensions and project-context discovery disabled.
One explicitly authorized `gpt-6-luna` API request succeeded and returned valid
JSON (71 input + 17 output tokens; estimated $0.0000156 at current list rates).
Other session histories remained empty. No packages or environment settings
were changed; the global Pi default is still gpt-6.2-sol, with Luna explicitly
selected for the test. See [checklist](reports/pi_preflight/checklist.json) and
[live evidence](reports/pi_preflight/live_smoke_test.json).
That preflight established readiness only; the offline contract/SDK bridge gate
above is subsequent implementation evidence, not a live-model race result.

The proposal's earlier 189-calls/race estimate assumes one combined per-lap
decision. Preserving the current private-pace then visible-pit protocol requires
369 calls per three-agent 61-lap race (3 pre-race + 3×61×2 stages), before any
retries. Example at 1,000 input/150 output tokens per call: about $0.0646/race
at $0.10/$0.50 per million tokens, without cache discounts, additional reasoning
or tools. Future host-side budgets must be explicit; no paid race is authorized
by the preflight check alone.

- Provide the same observations used by non-LLM controllers.
- Require a strict structured action schema.
- Allow a short decision explanation without letting it control physics.
- Define timeout, invalid-output, and fallback behavior.
- Keep the implemented Pi transport contract versioned. Keep all
  authoritative facts separate from agent-generated explanations/memory.
- Specify and measure actual serialized prompt size, especially with payoff
  tables. Enforce live time, output-token, call and race-budget limits in the
  future approved host; default to offline, with no paid retries/compaction.
- Structured validation, own/public filtering and selected adversarial boundary
  cases now have offline SDK tests. Live provider integration and broader model
  behavior evaluation remain future work; mock success is not a live-model result.

#### 7.3 Private pre-race plans and fictional team profiles — Complete (offline)

Implemented in `full_race/agent_planning.py`, with optional planning enabled by
`AgentConfig(pre_race_planning=True, profile=...)`. Supported profiles are
`redbull`, `mercedes`, `ferrari` and `neutral`. They share the same competent
objective/rules and differ only in soft tactical preferences. No profile forces
Push, a bad call or different actions. The current SDK fake provider tests the
interface, not real personality-dependent model behavior.

Version `pi-agent-v2` extends START with a private advisory plan: owner ID,
physical tyre-set sequence, ordered pit windows, overall pace approach and
bounded SC/VSC/traffic contingencies. Start and plan are accepted atomically.
Shape, ownership, available inventory, no reuse, compound rules, stop limits,
window ordering/bounds and existence of a legal full-race execution are checked.
Malformed or illegal plans use a deterministic nominal planner's legal start
and plan together. No Nash equilibrium or recommended plan is supplied in the
starting request. Valid plans need not be nominally optimal.

Profiles appear in every own-team context. The validated plan is stored privately
and supplied as a bounded defensive copy on later calls; it never commands
physics or forces later pace/pit actions. Model output cannot modify profile,
owner or authoritative environment facts. The v2 interface keeps memory updates
disabled; Phase 7.4 adds optional v3 memory, with payoff assistance still in 7.5. The v1 neutral interface is
preserved for existing tests/examples.

START has a separate 1,024-token conservative output allowance (lap decisions
remain 256 by default), so future paid-run manifests must account for the larger
pre-race responses. No paid backend is enabled. No installation or environment
changes, real credentials or paid calls are required for these checks.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_planning_smoke
```

Evidence: [v2 schema](schemas/pi_agent_v2.json),
[smoke report](reports/phase7_3/smoke_report.json),
[validated plans](reports/phase7_3/valid_plans.json),
[invalid-plan fallback](reports/phase7_3/invalid_plan_plans.json).
Two six-lap, three-team Pi SDK fake-provider cases each execute 39 decisions,
finish legally, action-replay exactly and reproduce with fresh controllers.
Normal case has zero fallbacks; invalid-plan case has one atomic fallback.
Network attempts and API requests/cost are zero. The host/logs retain private
plans for research; rivals' model requests do not receive them.
All 424 tests pass in `pi_agent`; see the
[completion record](reports/phase7_3/completion.json) and
[regression log](reports/phase7_3_regression_tests.log).

- Ask each agent for starting tire, main plan, pit windows, and contingencies.
- Validate the plan against inventory and rules.
- Store it in that team's private memory.
- Add fictional, competent team profiles: Red Bull assertive/opportunity-seeking;
  Mercedes measured/robust/tyre-conscious; Ferrari flexible/tactically creative.
  These are experimental personalities, not historical claims. All pursue the
  same objective with equal rules and information. Never force poor decisions
  or make aggressive teams always choose Push. Include a neutral profile.

#### 7.4 Compact private strategy memory and isolation — Complete (offline)

Implemented `full_race/agent_memory.py` and `agent_memory_smoke.py` with optional
`AgentConfig(pre_race_planning=True, memory_enabled=True)`. Version
`pi-agent-v3` preserves v1/v2 compatibility and adds an optional `memory_update`
to each existing decision response. No extra summarization/model call is needed.
Updates replace, rather than append to, the previous notes.

Memory contains owner ID, intention (160 characters), up to three uncertainties,
three lessons and three reconsideration conditions (100 characters/item), capped
at 1,536 serialized bytes. It cannot update personality, plan, race facts,
inventory, identity or other teams. Notes are explicitly non-authoritative:
current observations and legal actions take precedence over any stale text.
Each request sends one defensive copy plus at most two recent own actions;
the full private history remains local. A 100-decision regression checks that
history growth does not grow the serialized request after the bounded window fills.

Parseable invalid memory inside the response budget rejects only that update,
retaining the legal action and last valid memory. Invalid actions, malformed or
oversized responses and timeouts use legal action fallback and retain memory.
Omitted/null updates keep memory unchanged. Accepted PACE memory is available to
the same team's PIT request; hidden opponent commitments stay hidden under the
2-second rule. Race start clears memory/revisions; late timed-out responses
cannot commit updates. The private pre-race plan remains separate/advisory.

Memory before/proposal/after, revision and rejection reasons are logged with
every action. Accepted/rejected transitions can be re-audited from saved JSON.
Output caps are 1,024 for START and 768 for memory-enabled lap calls; future
paid estimates must include these caps and updated context, then obtain fresh
explicit user permission. The paid backend remains disabled.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_memory_smoke
```

Evidence: [v3 schema](schemas/pi_agent_v3.json),
[SDK smoke report](reports/phase7_4/smoke_report.json),
[valid transitions](reports/phase7_4/valid_decisions.json),
[fault transitions](reports/phase7_4/faults_decisions.json).
All 433 regression tests pass in `pi_agent`. Both six-lap, three-team SDK
fake-provider cases complete 39 decisions, finish legally and reproduce actions
and memory with fresh controllers. Normal: 39 accepted updates, no fallbacks.
Fault case: 34 accepted, two memory rejections and three action fallbacks.
Largest observed memory is 205 bytes. Zero network attempts/API requests and
$0 API usage; this does not evaluate live-model memory quality. Next is 7.5.

- Give each team separate context and race history.
- Prevent access to other teams' private plans and estimates.
- Permit only public observations and environment-provided information.
- Keep three persistent logical team identities and host-managed private plans,
  compact memory summaries and full local logs. Use fresh bounded model context
  per call rather than repeatedly sending an ever-growing transcript. Context
  contains personality, current observation, validated plan/memory and a small
  recent-action window. Validate proposed memory updates; they cannot overwrite
  environment facts. No shared conversation or opponent private memory.
- Disable filesystem, shell, browsing, extensions, automatic project discovery
  and other tools unless a narrowly scoped tool is explicitly designed later.
- Test private-state canaries, cross-team contamination and hostile responses;
  Phase 7.1 scoped-view tests and independent mock histories are the starting point.

#### 7.5 Optional unsolved payoff-table assistance — Complete (offline)

Implemented `full_race/agent_payoffs.py` and `agent_payoff_smoke.py`.
Enable with `AgentConfig(pre_race_planning=True, memory_enabled=True,
payoff_assistance=True)`. Version `pi-agent-v4` adds optional numerical forecasts
to the existing fresh-context SDK bridge, preserving v1/v2/v3 and assistance-off
controls. START remains unassisted; no starting equilibrium is calculated.

Each team gets its exact own state and public-only rival estimates. The builder
uses only the existing public state-estimation helpers and joint physics/value
evaluator, never a game response tree or equilibrium solver. Rivals' current
pace is Normal; future continuation is approximate individual optimization,
not full future battles. Actual private rival wear, pace, plans, sampled physics
and future event schedules/draws are not read. Public compound history estimates
remaining rival inventory under the one-set-per-compound model.

PACE enumerates all current legal joint pit/tyre choices across own enabled pace
modes. PIT fixes own committed pace and filters only on actually visible earlier
commitments, preserving all hidden alternatives under the 2-second rule. Stable
action-based order is independent of numerical costs. Each row has action labels,
expected positions, total race seconds and a legal-finish feasibility flag.
Terminal-infeasible combinations remain explicitly present with null forecasts;
they are not silently pruned. Action menus plus Cartesian coverage validation
detect missing rows. Values use 6 position decimals and 3 second decimals.
No recommendation, highlighted winner, Nash result, best-response choice or
selected response path is included. Agents retain action selection.

Table bytes and entire request bytes are measured and logged. Defaults are
12,000 table bytes and the existing 16,000 request bytes. If either limit is
exceeded, the entire table is omitted with an explicit reason and the model
still chooses from legal actions; only base-request/response failures invoke
deterministic action fallback. No partial row trimming. Host logs preserve the
computed table separately from what the requesting agent actually received.
The SDK bridge has a bounded 65,536-byte protocol envelope ceiling; the smoke
uses explicit 24,000 table/32,000 request limits and records actual smaller sizes.
Any future paid-run estimate must include these larger inputs and requires new
explicit user permission. The paid backend remains disabled.

```bash
/Users/emilysmart/miniforge3/envs/pi_agent/bin/python -B -m full_race.agent_payoff_smoke
```

Evidence: [v4 schema](schemas/pi_agent_v4.json),
[smoke report](reports/phase7_5/smoke_report.json),
[example pace table](reports/phase7_5/example_pace_table.json),
[example pit table](reports/phase7_5/example_pit_table.json).
Real Pi SDK/fake-provider cases cover assisted, unassisted and tiny-table-budget
races, legal finish, exact/fresh-controller replay, saved coverage and memory
audits. Each case has 39 decisions over six laps and three teams. Assisted sends
all 36 lap tables; disabled sends none; tiny budget explicitly omits all 36,
without forcing action fallbacks. Numerical consistency, hidden-information
canaries, future-seed independence, committed pace, complete combinations,
request-budget fallback and terminal-infeasible rows have targeted tests.
Zero network/API requests and $0 usage; identical fake actions do not establish
any benefit from numerical assistance. Next is 7.6, with offline design before
any separately approved paid model comparison.
All 441 tests pass in `pi_agent`; see the
[completion record](reports/phase7_5/completion.json) and
[regression log](reports/phase7_5_regression_tests.log). Largest assisted smoke
request is 14,246 bytes, including a 9,465-byte table, versus 4,974 maximum bytes
without assistance. Measure actual tokens before proposing paid execution.

- Send the current observation and relevant memory.
- Parse and validate the returned action.
- Apply a deterministic fallback for invalid or late responses.
- Log the observation, response, explanation, and final action.
- Add optional payoff-table assistance: compute all legal joint pit/tyre
  combinations from the requesting team's exact own state and public rival
  estimates. Include each car's forecast position/time and declared assumptions
  (including Normal rival pace), not private actual opponent states or actions.
- PACE table: separate own Conserve/Normal/Push possibilities with hypothetical
  joint pit combinations and no current hidden commitments. PIT table: own pace
  is committed; condition only on actual earlier commitments visible under the
  2-second rule. Preserve all legal uncertainty-relevant combinations.
- Supply forecasts only: no recommended action, highlighted winner, Nash
  equilibrium, best-response selection or solved response path. Agent decides
  whether to use the forecasts; predictions are approximate, not guaranteed.
- Budget table serialization before authorizing live calls. Do not silently
  expose extra private state or remove important action rows to fit context.

#### 7.6 Compare with baselines — Offline matrix and live pilot complete

The free matrix completed 114 races / 1,069 shared laps: 107 six-lap integration,
profile and fault checks, plus seven 61-lap feasibility races. It uses the
installed Pi SDK with a fake provider, no network and $0 API charges. Short
runs use seeds 0/1; full feasibility runs use seed 0. Mixed short lineups rotate
all six assignments; named profiles and payoff assistance have separate controls.
Seven lineups cover Pi/fixed/reactive, Pi/game/baseline-adaptive, Pi/game/fixed,
all-Pi, all-baseline-adaptive, all-game and all-fixed. See the
[offline report](reports/phase7_6/summary.md). These are pipeline checks, not AI performance evidence.

The explicitly authorized live GPT-6-luna pilot completed 12 races × 61 laps
(732 shared laps), seed 0, Pi/game/fixed with six grid rotations and assistance
off/on. There were 1,476 live calls, taking 26.4 minutes. Recorded token charges
were **$0.3193875**, reconciled against provider-reported usage with no unresolved
reservations. Neither the user's $2 notification nor $4 stop limit was reached.
There were 2,915,235 input and 55,728 output tokens, no cache or reasoning tokens,
and no automatic retries. Pi received 732 unsolved payoff tables.

All races passed action replay, recorded-response replay and matched-control
checks. One malformed JSON response used a legal fallback; all other decisions
were accepted. The full regression suite passes **455 tests**. Evidence:
[live summary](reports/phase7_6_live/summary.md),
[completion and reconciliation](reports/phase7_6_live/completion.json),
[budget ledger](reports/phase7_6_live/budget.json),
[regression log](reports/phase7_6_live_regression_tests.log).

Game theory won all 12 races, fixed finished second, and Pi third. Pi's mean gap
to the winner was 124.922 s unassisted and 81.470 s assisted. This is a one-seed
pilot, not a general superiority claim. No profile rotation, all-Pi or other
live lineup was included in this paid pilot; those broader live comparisons
remain pending and require fresh permission and cost estimates.

`full_race/pi_live.py` implements durable conservative cost reservations and
usage reconciliation; uncertain costs halt further calls. Only the run-specific
live adapter is allowed through the controller. No tools, compaction, paid
retries, environment modifications or package installations were used. Future
paid tasks require new explicit permission. The saved `pi_fake` controller kind
is legacy; these live records have `metadata.backend = live`.

Review early repeated stops, long Soft stints, unused optional memory and JSON
compliance in 7.7. Fresh lap requests do not repeat the static compound models
and race parameters supplied at START; the pilot therefore evaluates the
current prompt/memory/controller pipeline. Audit whether those public constants
should accompany every fresh context before stronger model comparisons.

#### 7.7 Seed-0 performance and behavior analysis — Complete (free audit)

Run `python -B -m full_race.agent_behavior_analysis` in the existing `pi_agent`
environment. It reads the 12 saved live races and writes `reports/phase7_7/`.
It blocks network connections and subprocess dispatch, makes no agent calls,
installs nothing, and leaves the source evidence unchanged. API cost: **$0**.

- **Performance:** separate Pi/game/fixed tables for assistance off/on, with
  P1/P2/P3 and equal-grid overall averages, wins, DNF counts, gaps and elapsed
  times. Each strategy has two starts per grid slot per condition. Do not pool
  conditions or interpret different opponents as a common-opponent benchmark.
- **Time accounting:** reconcile all signed lap components and initial offsets
  to elapsed time for all 36 car starts. Report actual degradation, pit loss,
  pace adjustment, traffic, warm-up and interaction contributions.
- **Behavior:** record all 732 Pi lap timelines, original pit/pace explanations,
  pit schedules, advisory plan deviations, actual tyre stints and VSC responses.
  Each race also has a readable lap-by-lap report.
- **Payoff review:** validate all 732 supplied tables. Compare actions only with
  rival choices held fixed (and own possible pit choice held fixed for PACE).
  Null/infeasible/incomplete contexts cannot establish dominance. No probabilities
  over rival actions or Nash solutions are imposed. There are 122 accepted
  decisions with a conditional forecast dominator and four explicit
  forecast-favors-stopping claims contradicted by those displayed forecasts.
- **Information and reliability:** verify all 732 pairwise PIT visibility sets
  against the 2-second threshold, strict observation schemas, unused optional
  memory (zero accepted updates), one malformed JSON fallback, original token
  charges and call latency. Public static model constants are sent at START but
  absent from fresh lap contexts; no prompt/controller fixes were made here.

Main observations: game finishes first, fixed second, Pi third from every grid
slot, in both conditions. Pi mean finishing gap is 124.922 s unassisted and
81.470 s assisted. This does not isolate general controller strength. Pi uses
Soft for 30–42 final-stint laps; unassisted rotation 1 switches Hard→Soft after
only two Hard laps and finishes with 10.53228 s of final-lap degradation. Game
pits at the lap-31 VSC for 13.2 s pit loss; fixed pits on lap 35 for 22 s.

Seed 0 contains one VSC lap per race, no SC, and disabled DNF risk. Neither SC
nor DNF adaptation can be evaluated from these races. Rotations share one
independent environment seed; no between-seed confidence interval is reported.
Model-response randomness and differing plans also limit causal attribution.

Evidence: [summary](reports/phase7_7/summary.md),
[machine-readable analysis](reports/phase7_7/analysis.json),
[performance CSV](reports/phase7_7/performance.csv),
[time decomposition](reports/phase7_7/time_components.csv),
[lap timelines](reports/phase7_7/pi_lap_timeline.csv),
[forecast audit](reports/phase7_7/payoff_audit.json),
[completion](reports/phase7_7/completion.json).

**Next decision remains pending:** agree on any public-model/context retention,
plan-progress/memory and JSON-format fixes; test them offline and freeze the
controller. Then select common-opponent comparisons, final seed count, budget
and stop rules. This audit selects no new seed count and authorizes no paid
validation or experiments. More seeds alone would not correct information or
explanation problems. Keep this pilot as development evidence if the controller
is revised. Full final-project performance conclusions remain pending new data.

##### Post-audit revision — Implemented and tested offline

The user authorized the context/justification changes and a rerun estimate,
not paid execution. New `AgentConfig(informed_context=True)` uses v5 requests:

- Repeat public nominal tyre equations, `wear_units/100`, degradation curves,
  mode time/wear adjustments, fuel, warm-up, pit loss and VSC/SC overrides at
  START/PACE/PIT. Include numerical examples derived from the engine.
- Clarify one-stop legality and maximum-stops versus minimum-compounds. Add
  factual own executed stop history, remaining stop budget, current nominal
  pit loss, compound-rule status and next advisory plan window.
- Require a four-field checkable pit justification only when pitting, capped
  at140 characters per field and targeting100–150 combined tokens. No extra
  API call; no forced numerical saving. Existing output limits remain in force.
- Preserve old v1–v4 schemas/replay; do not disclose rival private state, future
  draws, a solved fixed plan or a Nash selection.

473 regression tests pass. All1,476 historical payloads upgrade within budgets;
all732 supplied tables are retained. Two6lap SDK fake-provider smoke races and
saved action/response replays pass with zero fallback. This proves interface
behavior, not improved live racing performance. No installs/env writes or paid calls.

[Revision report](reports/phase7_7_context_revision/summary.md),
[completion](reports/phase7_7_context_revision/completion.json),
[cost estimate](reports/phase7_7_context_revision/rerun_estimate.json),
[v5 schema](schemas/pi_agent_v5.json).

Same seed0 pilot rerun estimate:12 races ×61laps, max1,476calls, six
Pi/game/fixed rotations, payoffoff/on: **$0.49–$0.71**; suggested budget$1.
Approximate measured-usage-plus-payload-delta estimate at checked Luna rates,
not exact tokenization. Changed decisions or memory use can change cost.
**No paid rerun is authorized or started.** Configure a fresh run-specific
approval/manifest/budget before live validation. Do not reuse the old closed
pilot's dated authorization as a new spending permit. Decide final seeds later.

##### Revised seed-0 live validation — Complete

After explicit user approval, the v5 rerun completed12×61lap races using seed0,
all six Pi/game/fixed grid assignments, assistanceoff/on.1,476settled calls,
26.8minutes, **$0.528924** recorded API charges, below the approved$1hard cap.
No unresolved reservation or paid work remains. All replay checks pass;474tests
pass. The original pilot artifacts were preserved, and bridge code was unchanged
during the run. No paid retries, package installs or shared-env writes.

| Pi condition | Mean finish | Wins | Original mean gap | Revised mean gap |
|---|---:|---:|---:|---:|
| No payoff tables |3.000|0/6|124.922s|58.075s|
| With payoff tables |2.667|1/6|81.470s|27.599s|

Revised assisted Pi grid means are P1=2.000,P2=3.000,P3=3.000; unassisted means
are3.000from every slot. Each cell contains two starts. Game/fixed statistics
remain separate for each condition in the report, not pooled across opponents.

Reliability remains important:52fallbacks (45reason-length,2pit-justification
length and5JSON-format failures),19changing a parsable model proposal. One START
failure selected the existing baseline fallback plan. Outcomes therefore belong
to the Pi-plus-fallback controller. Review format handling before claiming pure
model performance. Seed0 has no SC and DNF is disabled; no broad scenario or
between-seed conclusion follows. No final experimental seed count is selected.

[Revised live results](reports/phase7_7_context_revision_live/summary.md),
[completion/cost audit](reports/phase7_7_context_revision_live/completion.json),
[grid performance](reports/phase7_7_context_revision_live/performance_by_grid.csv),
[original comparisons](reports/phase7_7_context_revision_live/original_vs_revised.csv).
Future paid work requires a new explicit approval, budget and run ID; this run's
authorization is closed. Earlier estimates and offline-approval flags are
pre-run snapshots, not current live status.

##### Response repair and bounded correction — Implemented offline

User approved implementation only, explicitly no Pi rerun.84Python-only tests
passed with network and subprocesses blocked; no Pi/SDK/API sessions or installs.

- Opt-in `response_recovery=True` keeps legal actions when only explanations
  are too long. Truncate reason to240characters and pit-justification fields
  to140, preserving raw text and warnings. Other action/plan fields are untouched.
- Recover exactly one complete top-level JSON object from prose/Markdown;
  multiple objects, malformed outer JSON, arrays, duplicate keys and nonfinite
  values cannot be silently guessed or repaired.
- Missing/invalid action, plan or required justification can receive at most
  one correction. Same stage/observation/legal actions/context/memory/history;
  only the instruction adds bounded validation feedback. No state advances or
  memory changes before acceptance. Failed correction uses legal fallback.
- Never resend after transport failure/timeout or hard response/token limits.
  Request/call limits still apply. Save both attempts and aggregate usage;
  recorded-response replay reproduces corrections without Pi.
- Both existing paid authorization scopes explicitly prohibit paid correction
  calls. A fresh approved estimate, run manifest, call allowance and budget are
  required to enable them. No paid run was started by this implementation.

Read-only classification of2,952saved responses shows50of52latest-pilot fallback
responses would be valid locally;2are ambiguous and need correction/fallback.
This does not re-run races or change historical finishing results. Old strict
policy remains the default for existing serialized configurations and replay.

[Handling report](reports/response_recovery/summary.md),
[completion](reports/response_recovery/completion.json),
[case evidence](reports/response_recovery/cases.json),
[Python-only regression log](reports/response_recovery_regression_tests.log).

##### Explicit payoff-table reading — Implemented; single-race spending approval pending

The user requested explicit table reading/comparison/citation and first-rotation
validation. `payoff_guidance=True` adds these instructions only with a delivered
table. It explains own index via `cars`, same-rival comparisons (same own pit
choice for PACE), expected-position then time, null/infeasible rows and explicit
justification for departures. No Nash/action recommendation is solved by code.

51Python-only tests pass with network/subprocesses blocked, including pure mock
single-race execution/replays. No Pi/SDK/API run. All122saved tables fit budgets.
Prepared test: seed0, assisted rotation1, PiP1/gameP2/fixedP3,61laps,123primary
calls and at most123corrections, **$0.06–$0.08estimate**, proposed **$0.15hard cap**.
Fresh cost approval is required before `--execute`, per the user's spending rule.
Code, prepared files and CLI flags do not grant conversational permission.

[Prepared test](reports/payoff_reading_rotation1/summary.md),
[proposal](reports/payoff_reading_rotation1/proposal.json),
[offline verification](reports/payoff_reading_rotation1/preflight.json).

##### Payoff-reading rotation1 live attempt — Incomplete, provider failure

User approved the prepared$0.15cap. Run stopped after lap14 when provider failed
the PIT response.31confirmed responses,32attempts; confirmed cost$0.0173252,
retained uncertain-call maximum$0.008576, maximum accounted$0.0259012.
No paid transport retry.3corrections succeeded,6format repairs; partial14lap
replay passes. No full-race performance result exists. Generic error prevented
recovering the exact provider cause; sanitized diagnostic logging improved only
after stop, without another API call. Preserve reservation and partial evidence.

[Partial report](reports/payoff_reading_rotation1/summary.md),
[completion record](reports/payoff_reading_rotation1/completion.json).

#### Phase 7 completion gate

Phase 7 is complete when three isolated agents can plan and finish reproducible
races through the same validated interface used by all baseline controllers.

### Phase 8: Optional extensions

#### 8.1 Weather

- Add dry, damp, wet, and drying track states.
- Add Intermediate and Wet compounds.
- Add forecast uncertainty and crossover calculations.

#### 8.2 Fourth team

- Measure performance and state-space growth before enabling it.
- Extend observations and traffic without changing controller contracts.

#### 8.3 Learned environment models

- Fit passing, degradation, and crash models from historical data.
- Keep synthetic fallback parameters for reproducible tests.

#### 8.4 Richer agent experiments

- Test aggressive, conservative, and position-defending objectives.
- Test limited communication or misinformation only if allowed by the course.
- Compare homogeneous and heterogeneous agent models.

#### Phase 8 completion gate

Optional work is complete only when it preserves the deterministic core tests
and produces measurable experimental value rather than complexity alone.

## Immediate recommendation

Build the deterministic single-car dynamic-programming planner first. Do not
add LLM decision-making yet. Once the planner is correct, turn its transitions
into a replayable full-race environment, then add three cars and non-LLM
controllers. Safety Cars, traffic, and uncertainty should be verified before
the final independent agents are attached to the stable observation/action
interface.
