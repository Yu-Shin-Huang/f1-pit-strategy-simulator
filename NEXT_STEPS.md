# Next Steps: Expanding the F1 Strategy Simulator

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
warm-up state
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
5. The new compound's warm-up penalty applies to the out-lap.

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

After the best plan is correct, retain the best several plans and calculate
pit windows using time-loss tolerances rather than arbitrary lap ranges.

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
- current fuel load;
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
Medium -> Medium -> Soft
```

For every family, it searches feasible pit laps and calculates the race to the
finish. Dynamic programming should reuse repeated future states rather than
naively simulating every full decision sequence.

The output should use pit windows where possible:

```text
Primary plan: Medium -> Hard
Target stop: laps 23-27

Alternative: Medium -> Medium -> Soft
Target stops: laps 18-21 and 43-47
```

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

- Define pre-race configuration, tire sets, and race rules.
- Start before lap 1 and optimize the starting compound.
- Implement memoized state, legal actions, transitions, and terminal checks.
- Track compound, tire age, tire inventory, and completed stops.
- Recover the fastest complete strategy.
- Validate against exhaustive search on very short races.

### Phase 2: Full deterministic environment

- Continue racing after every pit stop.
- Support one-, two-, and three-stop strategies.
- Return alternative strategies and pit windows.
- Add fuel-load evolution and configurable car pace.
- Replay the selected strategy lap by lap to verify DP totals.

### Phase 3: Three cars and non-LLM controllers

- Add three teams with one car each.
- Implement positions, gaps, and pit-exit order.
- Add fixed-plan and rule-based controllers.
- Connect the existing sequential game-theory logic to DP continuation values.
- Keep the environment deterministic during initial validation.

### Phase 4: Race-control states

- Add manually specified VSC and Safety Car periods.
- Implement reduced pit loss, reduced degradation, and field compression.
- Add probabilistic events after deterministic behavior is tested.

### Phase 5: Traffic and overtaking

- Track simplified field positions or traffic groups.
- Add dirty air and pit-exit traffic.
- Begin with deterministic passing cost.
- Progress to attacker-versus-defender pass probabilities.

### Phase 6: Stochastic evaluation

- Add parameter distributions and Monte Carlo evaluation.
- Add seeded crashes and event timing.
- Report expected outcomes and probabilities rather than only one predicted
  finish gap.

### Phase 7: Independent AI agents

- Give every team an isolated plan, memory, and observations.
- Require structured, validated actions.
- Compare agents with fixed, rule-based, and game-theory baselines.
- Evaluate adaptation, consistency, legality, and race performance.

### Phase 8: Optional extensions

- Add weather and wet-weather compounds.
- Add a fourth team.
- Add learned passing and crash models.
- Add richer communication or team-personality experiments.

## Immediate recommendation

Build the deterministic single-car dynamic-programming planner first. Do not
add LLM decision-making yet. Once the planner is correct, turn its transitions
into a replayable full-race environment, then add three cars and non-LLM
controllers. Safety Cars, traffic, and uncertainty should be verified before
the final independent agents are attached to the stable observation/action
interface.
