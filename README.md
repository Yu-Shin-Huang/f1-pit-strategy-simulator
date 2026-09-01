# F1 Pit Strategy Game Theory Simulator

A dependency-free Python simulation of the final pit window between Car A (the
leader) and Car B (the chaser). It builds a 2x2 payoff matrix on every lap,
uses backward induction to account for rational responses, and advances a
rolling horizon until B's optimal decision is to pit.

Payoffs are finish-line track position in seconds:

- positive: Car B wins;
- negative: Car A wins.

The live `gap` is signed: positive means B is behind A, while negative means B
has moved ahead during the rolling simulation.

## Big-picture structure

The simulator is organized as a five-stage decision system:

```text
Race inputs and current state
             |
             v
      Physical timing model
             |
             v
   Four strategic race scenarios
             |
             v
 Backward-induction matrix solution
             |
             v
Advance one lap or trigger the pit stop
```

### 1. Race inputs and current state

The race state describes the situation at the beginning of the lap being
evaluated:

- current race lap;
- number of laps remaining, including the current lap;
- B's time gap to A;
- A's current tire age;
- B's current tire age.

The race parameters describe the assumptions used to predict future timing:

- base lap time;
- linear and quadratic tire degradation;
- pit-lane time loss;
- traffic penalty for B's immediate undercut;
- clean-air benefit when B stays out after A pits;
- cold-tire warm-up penalty on the pit lap.

Together, the state and parameters provide all the information needed to test
different stopping schedules from the current lap to the checkered flag.

### 2. Physical timing model

This layer does not decide which strategy is best. It answers a narrower
question: **if a car follows a particular pit schedule, how long will it take
that car to reach the finish?**

The normal lap time on tires of age `x` is:

```text
lap_time(x) = base_time + alpha * x + beta * x^2
```

The linear term represents ordinary wear. The quadratic term represents the
increasingly severe loss of performance associated with a tire cliff.

If a car pits on a lap, that lap costs:

```text
base_time + pit_loss + warmup_penalty
```

The following lap begins with tire age zero. The simulator adds every lap from
the current point to the finish, so each proposed pit lap produces one total
remaining race time.

### 3. Four strategic scenarios

On every lap, the simulator constructs the following matrix:

| Current-lap action | B pits | B stays out |
|---|---:|---:|
| **A pits** | Both pit | B attempts an overcut |
| **A stays out** | B attempts an undercut | Both continue |

Every cell contains a **finish-line payoff**, not merely the time gained or
lost on the current lap. Future pit stops and all remaining racing laps are
included in the value.

#### Both pit

A and B pit on the current lap. Both pay the normal pit and warm-up costs and
then complete the race on fresh tires. Their finish times are compared after
including the gap that existed when the decision was made.

#### B attempts an overcut

A pits now while B stays out. B gains clean air for the laps before its own
stop. The simulator tries every allowed future pit lap for B, carries each
schedule to the finish, and selects the one producing the greatest payoff for
B. That best result becomes the overcut cell.

#### B attempts an undercut

B pits now, paying the normal stop costs plus the traffic penalty. A observes
the stop and can counter on any later available lap. The simulator tries all
of those A counter-stop laps and carries each one to the finish. A selects the
counter-strategy producing the smallest payoff for B. That worst-case result
for B becomes the undercut cell.

#### Both continue

Neither car pits on the current lap. The cell represents the future game: B
tests its possible later stops, and A selects its strongest response to each
one. B then retains the future plan with the greatest guaranteed payoff.

### 4. Finish-line payoff

All four scenarios use the same payoff convention. Let:

- `T_A` be A's simulated time from the current lap to the finish;
- `T_B` be B's simulated time from the current lap to the finish;
- `gap` be B's current time behind A.

The payoff is:

```text
payoff = T_A - (gap + T_B)
```

The gap is added to B's remaining time because B reaches the current reference
point later than A. The result is interpreted as follows:

- `payoff > 0`: B finishes ahead by that many seconds;
- `payoff < 0`: A finishes ahead by the absolute value;
- `payoff = 0`: the cars finish together.

For example, suppose A requires 100 seconds to finish, B requires 97 seconds,
and B is currently 2 seconds behind:

```text
payoff = 100 - (2 + 97) = +1 second
```

B is predicted to finish one second ahead.

## Detailed undercut payoff calculation

When B considers pitting on the current lap, its matrix payoff is constructed
by working forward to the finish and backward through A's response.

### Step 1: Simulate B to the finish

With `N` laps remaining, B pits immediately. Its pit-lap time is:

```text
B pit lap = base_time + pit_loss + warmup_penalty + traffic_penalty
```

B then completes the other `N - 1` laps on fresh tires. Its total time is:

```text
T_B = B pit lap
      + lap_time(0)
      + lap_time(1)
      + ...
      + lap_time(N - 2)
```

### Step 2: Generate every rational response available to A

A cannot undo B's current stop, but it can choose when to make its own stop.
The simulator evaluates:

```text
A pits next lap
A pits two laps from now
A pits three laps from now
...
A pits on the last available lap
```

For a counter-stop delayed by `k` laps, A's total time is:

```text
T_A(k) = time on old tires before the stop
         + pit-lap time
         + time on fresh tires after the stop
```

The old-tire section uses A's current tire age and continues increasing it by
one on each lap. The fresh-tire section restarts at age zero after the stop.

### Step 3: Calculate a finish payoff for every A response

For each possible counter-stop `k`, the simulator calculates:

```text
P(k) = T_A(k) - (gap + T_B)
```

This produces a list of complete finish-line outcomes, one for each strategy
A could choose after observing B's stop.

### Step 4: Select A's optimal defense

A wants B's finish advantage to be as small as possible. Therefore, A chooses:

```text
k* = the counter-stop lap that minimizes P(k)
```

The undercut payoff entered into the matrix is:

```text
undercut payoff = P(k*)
```

This is the core backward-induction idea: B must evaluate pitting now under the
assumption that A will respond optimally, rather than assuming a convenient or
fixed A pit lap.

For example, suppose B's effective finish time, including its current gap, is
927.0 seconds:

| A's counter-strategy | A finish time | B payoff |
|---|---:|---:|
| Pit next lap | 926.0 s | -1.0 s |
| Pit in two laps | 927.5 s | +0.5 s |
| Pit in three laps | 929.0 s | +2.0 s |

A chooses to pit next lap because `-1.0` is the smallest payoff for B. The
undercut cell is therefore `-1.0 s`, meaning A is predicted to defend the lead
by one second under its optimal counter-strategy.

## Solving the payoff matrix

After calculating all four cells, the simulator determines the value of B's
two current choices.

If B pits, A chooses between pitting immediately and staying out to counter
later:

```text
value of B pit = min(both-pit payoff, undercut payoff)
```

If B stays out, A chooses between pitting immediately and continuing:

```text
value of B stay = min(overcut payoff, continuation payoff)
```

A uses `min` because A wants the smallest possible payoff for B. B then chooses
the action with the larger guaranteed result:

```text
B decision = max(value of B pit, value of B stay)
```

This does not necessarily mean B will be predicted to win. If both values are
negative, B selects the action leading to the smaller predicted loss. Exact
ties favor staying out, preserving the option to reconsider next lap.

## Rolling-horizon simulation

The matrix is rebuilt at the start of every lap.

If B's optimal choice is to stay out:

1. Both cars complete the current lap on their existing tires.
2. Both tire ages increase by one.
3. Their individual lap times update the live gap.
4. The number of remaining laps decreases.
5. A new payoff matrix is generated from the new state.

If B's optimal choice is to pit:

1. The rolling loop stops.
2. A's best counter-stop lap is reported.
3. The complete finish times determine the predicted winner.
4. The absolute payoff becomes the predicted finish margin.

The final output therefore includes both the decision process—one matrix per
lap—and the resulting pit trigger, optimal defensive response, predicted
winner, and finish-line gap.

## Run

From this directory:

```bash
python3 main.py
```

All race and tire assumptions can be changed from the command line:

```bash
python3 main.py --lap 42 --laps 16 --gap 1.4 --age-a 20 --age-b 17 \
  --alpha 0.05 --beta 0.002 --pit-loss 22 --traffic-penalty 3 \
  --clean-air-bonus 0.5 --warmup-penalty 1.5
```

For a full option list, run `python3 main.py --help`.

## Real-race preset: Singapore 2019

The included `singapore-2019` scenario represents the start of lap 19 of the
2019 Singapore Grand Prix:

- Car A: race leader Charles Leclerc;
- Car B: strategic chaser Sebastian Vettel;
- 43 laps remaining in the 61-lap race;
- both cars on 18-lap-old starting soft tires;
- B approximately 3.502 seconds behind A.

Run it with:

```bash
python3 main.py --scenario singapore-2019
```

List all available presets with:

```bash
python3 main.py --list-scenarios
```

In the actual race, Vettel stopped on lap 19 and Leclerc stopped on lap 20.
Vettel's undercut put him ahead, and he won the race by 2.641 seconds. The
official lap analysis and pit-stop summary establish the laps, lap times, and
stop sequence. The simulator coefficients are deliberately simplified and
calibrated to the reported roughly four-second one-lap undercut swing.

This preset is a pit-window case study, not an exact race replay. The real race
included traffic, pace management, driver instructions, fuel effects, and
three late safety-car periods that the current model does not represent.

There is also one fundamental tire simplification: the real Ferraris changed
from worn soft tires to hard tires, whereas the current simulator applies the
same degradation coefficients before and after a stop. With the supplied
calibration, the model recommends a later stop than Vettel's actual lap-19
stop because it incorrectly projects the fresh set with the old set's wear
curve across the long run to lap 61. This mismatch makes the preset a useful
validation case and identifies compound-specific degradation as the clearest
next physics improvement; the preset is not tuned to force the historical
decision.

Command-line values can override individual preset assumptions. For example:

```bash
python3 main.py --scenario singapore-2019 --traffic-penalty 1.5
```

Sources:

- [FIA race lap analysis](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racelapanalysis_v01.pdf)
- [FIA pit-stop summary](https://www.fia.com/sites/default/files/2019_15_sgp_f1_r0_timing_racepitstopsummary_v01.pdf)
- [Formula 1 race report](https://www.formula1.com/en/latest/article/race-report-highlight-singapore-grand-prix-2019.6dwF1Ea7RzSbwtt8jwKzyZ)
- [Formula 1 undercut analysis](https://www.formula1.com/en/latest/article/jolyon-palmers-analysis-singapore-and-the-art-of-undercutting.1NgVyVsZnHTDEA9wi0s5lW)
- [Official Formula 1 result](https://www.formula1.com/en/results/2019/races/1014/singapore/race-result)

## Summary of model assumptions

- A pit lap costs `base_time + pit_loss + warmup_penalty`; the next racing lap
  begins at tire age zero.
- An immediate B undercut includes the traffic penalty. A evaluates every
  later counter-stop and chooses the payoff least favorable to B.
- If A pits while B stays out, B evaluates every later stop and receives the
  clean-air bonus for each intervening lap.
- If both stay out, B chooses a future stop and A selects its best response.
- In the matrix solution, A minimizes B's payoff within each B action; B then
  chooses the action with the larger guaranteed payoff. Exact ties favor
  staying out because it preserves B's option to act on the next lap.

## Test

```bash
python3 -m unittest -v
```
