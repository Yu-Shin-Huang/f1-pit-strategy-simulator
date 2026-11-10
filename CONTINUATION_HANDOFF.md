# F1 Pit Strategy Simulator — Continuation Handoff

Use this file when continuing the project in a new Codex/chat session. Start
the new session from the repository root and ask it to read this file,
`README.md`, and the relevant section of `NEXT_STEPS.md` before editing.

## Quick continuation prompt

Copy this into the new chat:

> Continue the F1 pit strategy simulator in this repository. First read
> `CONTINUATION_HANDOFF.md`, `README.md`, and `NEXT_STEPS.md`. Inspect the git
> status and existing tests before changing anything. Phases 1–4 are complete,
> Phases 5.1–5.3 are implemented; the next planned task is Phase 5.4.
> Preserve the modeling decisions and information boundaries documented in
> those files. Propose Phase 5.4 before implementing it unless I explicitly ask
> you to implement it.

## Repository and current Git state

- Repository: `https://github.com/Yu-Shin-Huang/f1-pit-strategy-simulator.git`
- Branch: `main`
- Phases 5.1 and 5.2, laptop setup, and this handoff were committed in
  `f2f6a55 Complete phase 5.2 dirty-air interactions and laptop setup`.
  The user confirmed pushing that commit to GitHub.
- Phase 5.4 is the next planned task. Earlier sections describing local work
  record its implementation history; the commit above includes that work.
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

## Next task: Phase 5.4

Propose pit-exit traffic evaluation before implementation. Keep team choices
limited to pit strategy and pace strategy; later passing models use pace mode
and the automatic proximity benefit, without introducing an Attack action.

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
  the pre-pass portion; that split-lap calculation is deferred to Phase 5.6.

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
