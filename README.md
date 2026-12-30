# F1 Pit Strategy Simulator

An interactive 3-car Formula 1 pit-stop and race-strategy simulator built in **pure Python** (zero external dependencies) and playable directly in your browser via GitHub Pages.

**[Play the Live Web Simulator →](https://yu-shin-huang.github.io/f1-pit-strategy-simulator/)**

---

## What You Can Do

- **Play as the Pit Wall (In Browser)**
  Drive Car 1 lap-by-lap against two AI opponents in your browser using Pyodide (Python compiled to WebAssembly—no backend or setup required). Choose whether to **stay out** or **pit** (and pick your tyre compound) plus your **pace mode** (`PUSH`, `NORMAL`, `CONSERVE`), then click to advance to the next lap.
- **Compare 4 Built-In Strategies Live**
  On every lap, see what each strategy recommends (`STAY OUT` or `PIT`) and why:
  - **Fixed Plan** — Follows the pre-race optimal Bellman dynamic-programming plan.
  - **Reactive** — Starts from the optimal plan and adapts to rivals and SC/VSC using pit windows.
  - **Game Theory** — Evaluates joint 3-car payoff forecasts each lap under imperfect information.
  - **Baseline-Adaptive** — Keeps the fixed plan unless a game-theory deviation clears an improvement threshold.
- **Run Full Multi-Car Simulations Locally**
  Execute deterministic or stochastic 3-car races from the command line, compare strategies across matched seeds, and audit race legality and replays.
- **Explore Realistic Race Dynamics**
  The environment owns the physical truth while teams observe only their own car's wear plus public rival timing:
  - Soft, Medium, and Hard tyre compounds with wear, warm-up, and compound/stop legality rules
  - Fuel-load penalties and driver pace modes (`PUSH` / `NORMAL` / `CONSERVE`)
  - Pit-lane time loss, front-to-back pit-call visibility (`pit_reaction_time_seconds`)
  - Traffic, overtaking battles, Virtual Safety Car (VSC), and Safety Car (SC)

---

## Quick Start

### 1. Play Online
Open the [GitHub Pages site](https://yu-shin-huang.github.io/f1-pit-strategy-simulator/), pick your race length, starting tyre, opponent strategies, and Race Control mode, then click **Start Race**.

### 2. Run Locally (Python 3.10+)
No third-party packages are required—the simulator uses only the Python standard library.

```bash
# Run the test suite
python -m unittest discover -s tests

# Run a sample 3-car game-theory race
python -m full_race.game_team_examples

# Rebuild the browser Pyodide bundle after editing full_race/
python scripts/build_web_bundle.py
```

---

## Repository Structure

```text
docs/                   # GitHub Pages web simulator (HTML, CSS, JS, py_bundle.zip)
full_race/              # Core 3-car environment, physics, solver, and strategy controllers
  web_simulator.py      # JSON-friendly lap-by-lap API used by the browser app
scripts/
  build_web_bundle.py   # Packages pure-Python simulator modules into docs/py_bundle.zip
tests/                  # Unit and integration tests
models.py               # Single-car baseline models
physics.py              # Baseline tyre and lap-time physics
scenarios.py            # Baseline pit-window scenarios
solver.py               # Baseline solver
```
