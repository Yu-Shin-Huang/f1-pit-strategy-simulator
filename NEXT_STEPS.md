# Next Steps: Expanding the F1 Strategy Simulator

## Current model

The current simulator studies one final pit window between two cars. The first
car acts first because it reaches pit entry first; the second car observes that
choice and responds. Both cars start the Singapore scenario on Soft tires and
can stay out, pit for Medium, or pit for Hard.

The next goal is to evolve this into a full-race strategy model that can plan
before the race and continuously revise the plan as the race develops.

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
 Rolling game-theory optimization each lap
                 |
                 v
 Revised stops, compounds, and race outcome
```

The pre-race plan is a baseline, not a commitment. The live solver should
recalculate after tire behavior, traffic, weather, or race-control conditions
depart from the original assumptions.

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

## Recommended implementation order

### Phase 1: Multi-stop engine

- Continue after a pit stop.
- Track compound, tire age, tire inventory, and completed stops.
- Enforce legal compound use.
- Support one-, two-, and three-stop strategies.

### Phase 2: Pre-race planner

- Start before lap 1.
- Make starting compound a legal optimization action.
- Search stop counts, compound sequences, and pit windows.
- Produce a primary plan and alternatives.

### Phase 3: Pace foundations

- Add fuel-load evolution.
- Add car and driver clean-air pace offsets.
- Fit compound curves from fuel-corrected historical stints.

### Phase 4: Race-control states

- Add manually specified VSC and Safety Car periods.
- Implement reduced pit loss, reduced degradation, and field compression.
- Add probabilistic events after deterministic behavior is tested.

### Phase 5: Traffic and overtaking

- Track simplified field positions or traffic groups.
- Add dirty air and pit-exit traffic.
- Begin with deterministic passing cost.
- Progress to attacker-versus-defender pass probabilities.

### Phase 6: Broader uncertainty

- Add parameter distributions and Monte Carlo evaluation.
- Add weather and wet-weather compounds.
- Report expected outcomes and probabilities rather than only one predicted
  finish gap.

## Immediate recommendation

Build the multi-stop engine first, followed by the pre-race planner. Those
changes establish the state transitions required for starting-tire selection,
Safety Car reactions, and strategy changes. Add deterministic Safety Car/VSC
events next, then introduce probabilities after the underlying rules are
verified.
