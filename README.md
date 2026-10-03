# F1 Pit Strategy Game Theory Simulator

A dependency-free Python simulation of the final pit window between the first
car (leader) and second car (chaser). Both begin on Soft tires and may choose `Stay
Out`, `Pit Medium`, or `Pit Hard`. The solver rebuilds the game each lap until
B's rational choice is to stop.

Payoffs are predicted finish-line gaps:

- positive: Car B wins;
- negative: Car A wins;
- zero: dead heat.

## System structure

```text
Race state and compound parameters
                 |
                 v
       Compound-specific physics
                 |
                 v
          Dynamic 3x3 matrix
                 |
                 v
        Backward-induction choice
                 |
                 v
       Advance one lap or pit now
```

The race state holds the current lap, remaining laps, signed gap, tire ages,
and current compounds. Positive gap means B is behind A; negative means B has
moved ahead.

## Compound physics

Each compound has its own pace and degradation curve:

```text
lap_time(compound, age)
    = compound.base_time
    + compound.alpha * age
    + compound.beta * age^2
```

`base_time` controls new-tire pace, `alpha` controls ordinary wear, and `beta`
creates the late-stint tire cliff. Each compound also has its own warm-up
penalty.

A pit lap costs:

```text
new_compound.base_time + pit_loss + new_compound.warmup_penalty
```

The following racing lap begins with tire age zero on the selected compound.

## Payoff matrix

At every lap, the action matrix is:

| First car \ Second car | Stay Out | Pit Medium | Pit Hard |
|---|---:|---:|---:|
| **Stay Out** | Continuation game | Medium undercut | Hard undercut |
| **Pit Medium** | B's best overcut | Both Medium | A Medium/B Hard |
| **Pit Hard** | B's best overcut | A Hard/B Medium | Both Hard |

Every cell is a complete finish-line prediction, not only the current-lap
gain. If both pit, the solver carries both selected compounds to the finish.

If the second car pits while the first car stays out, the second car's compound
is fixed by the column. The first car's future schedule is evaluated across
every remaining stop lap on Medium and Hard.

If the first car pits while the second car stays out, the second car searches
every future stop lap on both Medium and Hard, including the clean-air benefit,
and selects its greatest payoff.

If both stay out, the second car considers every later lap and compound. For
each candidate, the first car searches every later lap and compound for its
best defense. This produces
the continuation value used by the rolling horizon.

## Finish payoff

Let `T_first` and `T_second` be the two simulated remaining race times and `gap` be the second car's
current deficit:

```text
payoff = T_first - (gap + T_second)
```

For example, if the first car needs 100 seconds, the second needs 97 seconds,
and the second car is two seconds behind, the payoff is `100 - (2 + 97) = +1`:
the second car wins by one second.

## Backward-induction decision

The game is sequential. The first car reaches the pit decision first. For each
possible first-car action, the second car observes that action and selects the
largest payoff in that row:

```text
response_value(first action)
    = maximum payoff across the second car's responses in that row
```

The first car anticipates those best responses and selects the row with the
smallest response value:

```text
decision = minimum across the three first-car row values
```

This is `min(first car) max(second car) payoff`. A negative result favors the
first car; a positive result favors the second car. Exact response ties favor
staying out because waiting preserves optionality.

Only when both selected actions are `Stay Out` do both cars run another lap and
rebuild the matrix. If either car pits, the selected cell supplies both cars'
current or future stop schedules and the simulation reports the predicted
finish.

## Detailed undercut calculation

Suppose B chooses `Pit Hard` now:

1. Simulate B's pit lap and every remaining lap on Hard.
2. Test A pitting Medium on every future lap.
3. Test A pitting Hard on every future lap.
4. For every A response, calculate `T_A - (gap + T_B)`.
5. A selects the response with the smallest payoff for B.
6. Store that result in the `A Stay Out / B Pit Hard` cell.

The same process constructs the Medium undercut cell. This preserves A's
freedom to stop on any remaining lap; there is no artificial five-lap response
limit.

## Real-race preset: Singapore 2019

The `singapore-2019` preset begins at the start of lap 19, after the first 18
laps have already happened:

- Car A: Charles Leclerc;
- Car B: Sebastian Vettel;
- 43 laps remaining in the 61-lap race;
- both on 18-lap-old Soft tires;
- B approximately 3.502 seconds behind.

In reality Vettel stopped for Hard on lap 19, Leclerc stopped for Hard on lap
20, and Vettel completed the undercut. Vettel eventually won by 2.641 seconds.

### How the compound parameters were chosen

| Compound | Base | Alpha | Beta | Warm-up |
|---|---:|---:|---:|---:|
| Soft | 105.000 s | 0.130 | 0.00600 | 0.5 s |
| Medium | 105.150 s | 0.050 | 0.00080 | 1.0 s |
| Hard | 105.400 s | 0.025 | 0.00035 | 1.5 s |

These are transparent modeling assumptions, not official Pirelli telemetry:

- Soft at age 18 gives about 109.3 seconds, close to the managed 109-second
  pre-stop laps in the official analysis.
- Medium starts 0.15 seconds slower than new Soft and has moderate wear.
- Hard starts 0.40 seconds slower and has the largest warm-up cost, but its low
  wear curve gives about 107.0 seconds at age 41. It can therefore model the
  long final stint without inheriting Soft's unrealistic cliff.
- The ordering is deliberate: Soft is fastest but fragile, Medium is balanced,
  and Hard is slowest initially but durable.

The exact coefficients should eventually be estimated from clean,
fuel-corrected stints. Circuit temperature, driver pace, traffic, and tire set
condition would all matter in a production model.

With these assumptions, the solver chooses `Vettel: Pit Hard` on lap 19. It
predicts Leclerc's strongest defense is to cover with Hard on lap 19, whereas
Ferrari actually stopped him one lap later. This is a simplified strategic
comparison rather than an exact pit-wall replay; the real race also included
traffic, team communication, pace management, and three late safety cars.

Sources:

- [FIA race lap analysis](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racelapanalysis_v01.pdf)
- [FIA pit-stop summary](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racepitstopsummary_v01.pdf)
- [Formula 1 race report](https://www.formula1.com/en/latest/article/race-report-highlight-singapore-grand-prix-2019.6dwF1Ea7RzSbwtt8jwKzyZ)
- [Formula 1 undercut analysis](https://www.formula1.com/en/latest/article/jolyon-palmers-analysis-singapore-and-the-art-of-undercutting.1NgVyVsZnHTDEA9wi0s5lW)
- [Official Formula 1 result](https://www.formula1.com/en/results/2019/races/1014/singapore/race-result)

## Run

```bash
python3 main.py --scenario singapore-2019
```

Run the original synthetic defaults with `python3 main.py`. List presets with
`python3 main.py --list-scenarios` and options with `python3 main.py --help`.
Individual command-line values can override scenario assumptions.

## Test

```bash
python3 -m unittest -v
```

## Full-race planner development

Roadmap steps 1.1–1.3 are implemented in `full_race_models.py`: immutable race
configuration, physical tire-set inventory, a hashable planning state,
starting-tire selection, and legal `Stay Out`/`Pit(set)` actions. Step 1.4 is
implemented in `full_race_physics.py`, with pure shared-fuel, degradation,
warm-up, and lap-time breakdown functions. Step 1.5 is implemented in
`full_race_transitions.py`: it applies legal stay-out and end-of-lap pit
actions, returns their immediate cost, and creates the next immutable state.
Steps 1.6 and 1.7 are implemented in `full_race_terminal.py` and
`full_race_solver.py`: terminal legality supplies the Bellman base case, and a
memoized solver calculates the fastest legal continuation and exact next
action from any valid state. The next milestone is Step 1.8, optimizing across
starting tire choices. See `NEXT_STEPS.md` for the incremental plan.

### Intentional full-race simplifications

- **Fuel:** every car starts with the same sufficient race fuel. The
  environment applies one shared lap-dependent time penalty that decreases as
  the race progresses. Teams cannot choose fuel quantity or fuel strategy.
- **Tire warm-up:** temperature is not simulated continuously. Each compound
  uses a discrete per-lap penalty profile, such as Hard `(1.0, 0.5)`, meaning
  one second is lost on the first out-lap and half a second on the next lap.
  Starting tires are assumed to be prepared and skip this profile.
- **Compound changes:** every ordinary dry-weather pit stop must select a
  different compound from the fitted tire. Consecutive same-compound stints
  such as Medium to Medium are excluded. A compound may be used again after an
  intervening compound, such as Medium to Hard to Medium. Damage and
  race-control exceptions are deferred until those events are modeled.

These assumptions keep the first dynamic-programming state finite and
inspectable. Car-specific fuel use and continuous tire temperature can be
added later if they become important to the project experiments.
