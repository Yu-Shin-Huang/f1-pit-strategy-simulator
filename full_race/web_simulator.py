"""Pure-Python, zero-Pi interactive race session API for the browser simulator.

Wraps MultiCarRaceEnvironment and the built-in programmed controllers
(Fixed Plan, Reactive, Game Theory, Baseline-Adaptive, plus Historical/Original
2026 Strategy for real-world Grand Prix presets) with a JSON-friendly
lap-by-lap API designed for Pyodide on GitHub Pages.
"""

from __future__ import annotations

from dataclasses import replace
import math
from typing import Any

from full_race.baseline_adaptive import BaselineAdaptiveController
from full_race.controllers import (
    FixedPlanRaceController,
    PaceDecision,
    PitDecision,
    PlanAwareReactiveController,
    PlanDeviationError,
    PreRaceTeamObservation,
    PublicCommittedPitDecision,
    SequentialPitObservation,
    StartingTireDecision,
)
from full_race.game_team import GameTheoryTeamController
from full_race.game_team_examples import game_team_config
from full_race.models import (
    BackgroundTrafficParameters,
    CarPerformanceParameters,
    CompoundModel,
    DriverPaceMode,
    FullRaceConfig,
    PassingMode,
    PassingParameters,
    Pit,
    RaceAction,
    RaceControlEvent,
    RaceControlMode,
    RaceControlState,
    RaceRules,
    SafetyCarParameters,
    SelectStartingTire,
    StayOut,
    TireSet,
    TrackInteractionParameters,
    VSCParameters,
    WEAR_UNITS_PER_NORMAL_LAP,
    create_initial_state,
    legal_race_actions,
    standard_pace_mode_models,
)
from full_race.multi_car_environment import (
    CarEntry,
    CarTeamRaceObservation,
    MultiCarRaceEnvironment,
    MultiCarRaceObservation,
)
from full_race.optimizer import StartingTireOption
from full_race.pit_windows import calculate_plan_pit_windows
from full_race.plan import FullRacePlan, recover_plan
from full_race.race_control_strategy import RaceControlContinuationSolver
from full_race.solver import FullRaceStrategySolver
from models import TireCompound

STRATEGY_LABELS = {
    "fixed": "Fixed Plan",
    "reactive": "Reactive",
    "game": "Game Theory",
    "baseline_adaptive": "Baseline-Adaptive",
    "original": "Original 2026 Strategy",
}

STRATEGY_DESCRIPTIONS = {
    "fixed": "Follows the pre-race optimal Bellman plan without adapting.",
    "reactive": "Starts from the optimal plan, then reacts to rivals and SC/VSC using pit windows.",
    "game": "Re-evaluates joint 3-car payoff forecasts every lap before choosing pace and pit.",
    "baseline_adaptive": "Keeps the fixed plan unless a game-theory deviation beats it past a threshold.",
    "original": "Follows the team's actual 2026 Grand Prix pit-stop laps and compound sequence.",
}

# Two fresh sets per compound so cars can reuse a compound (e.g., M -> H -> M)
# while still obeying the minimum-2-distinct-compounds race rule.
SIX_SET_ALLOCATION = (
    TireSet("S1", TireCompound.SOFT),
    TireSet("S2", TireCompound.SOFT),
    TireSet("M1", TireCompound.MEDIUM),
    TireSet("M2", TireCompound.MEDIUM),
    TireSet("H1", TireCompound.HARD),
    TireSet("H2", TireCompound.HARD),
)

# 2026 F1 Constructors' Championship Top 5 teams calibrated from official OpenF1
# lap-by-lap race timing (session_key=11326, 2026 British GP at Silverstone).
# See scripts/calibrate_silverstone_2026.py for the fuel-corrected within-stint OLS fit:
#   - clean_air_pace_offset: empty-fuel Medium intercept relative to Ferrari (91.325s)
#   - degradation_multiplier: precision-weighted within-stint OLS slope / field mean (0.0694 s/lap),
#     clamped gently to [0.75, 1.35] for physical stability.
TOP_5_TEAMS_2026: dict[str, dict[str, Any]] = {
    "ferrari": {
        "id": "ferrari",
        "name": "Ferrari",
        "short_name": "FER",
        "driver": "C. Leclerc (#16)",
        "color": "#E8002D",
        "clean_air_pace_offset": 0.000,
        "degradation_multiplier": 1.13,
        "warmup_multiplier": 1.00,
        "fitted_deg_sec_per_lap": 0.0782,
        "strategies": {
            "silverstone": {
                "starting_set_id": "M1",
                "pit_schedule": {25: "H1", 48: "S1"},
                "summary": "Medium → Hard (L25) → Soft (L48 SC)",
            },
        },
    },
    "mercedes": {
        "id": "mercedes",
        "name": "Mercedes",
        "short_name": "MER",
        "driver": "G. Russell (#63)",
        "color": "#27F4D2",
        "clean_air_pace_offset": 0.462,
        "degradation_multiplier": 0.75,
        "warmup_multiplier": 0.95,
        "fitted_deg_sec_per_lap": 0.0375,
        "strategies": {
            "silverstone": {
                "starting_set_id": "M1",
                "pit_schedule": {23: "H1", 34: "M2"},
                "summary": "Medium → Hard (L23) → Medium (L34)",
            },
        },
    },
    "red_bull": {
        "id": "red_bull",
        "name": "Red Bull Racing",
        "short_name": "RBR",
        "driver": "I. Hadjar (#6)",
        "color": "#3671C6",
        "clean_air_pace_offset": 0.490,
        "degradation_multiplier": 1.27,
        "warmup_multiplier": 0.95,
        "fitted_deg_sec_per_lap": 0.0882,
        "strategies": {
            "silverstone": {
                "starting_set_id": "M1",
                "pit_schedule": {19: "H1", 38: "M2"},
                "summary": "Medium → Hard (L19) → Medium (L38 VSC)",
            },
        },
    },
    "mclaren": {
        "id": "mclaren",
        "name": "McLaren",
        "short_name": "MCL",
        "driver": "L. Norris (#1)",
        "color": "#FF8000",
        "clean_air_pace_offset": 0.850,
        "degradation_multiplier": 1.22,
        "warmup_multiplier": 1.00,
        "fitted_deg_sec_per_lap": 0.0845,
        "strategies": {
            "silverstone": {
                "starting_set_id": "M1",
                "pit_schedule": {28: "H1", 38: "M2"},
                "summary": "Medium → Hard (L28) → Medium (L38 VSC)",
            },
        },
    },
    "racing_bulls": {
        "id": "racing_bulls",
        "name": "Racing Bulls",
        "short_name": "RB",
        "driver": "L. Lawson (#30)",
        "color": "#6692FF",
        "clean_air_pace_offset": 1.780,
        "degradation_multiplier": 0.84,
        "warmup_multiplier": 1.05,
        "fitted_deg_sec_per_lap": 0.0586,
        "strategies": {
            "silverstone": {
                "starting_set_id": "M1",
                "pit_schedule": {28: "H1", 47: "S1"},
                "summary": "Medium → Hard (L28) → Soft (L47)",
            },
        },
    },
}

DEFAULT_REAL_TEAMS = ("ferrari", "mercedes", "red_bull")

# 2026 British Grand Prix (Silverstone) — calibrated from OpenF1 session_key=11326:
# 52 laps, C1/C2/C3 compounds, Lap 22 VSC, Lap 39 VSC, Laps 48-52 Safety Car.
REAL_RACES: dict[str, dict[str, Any]] = {
    "silverstone": {
        "name": "2026 British Grand Prix (Silverstone)",
        "race_laps": 52,
        "track_base_time": 91.6,
        "pit_loss": 20.0,
        "lap_1_fuel_time_loss": 3.0,
        "race_control_events": (
            RaceControlEvent(22, RaceControlState.VSC, 1),
            RaceControlEvent(39, RaceControlState.VSC, 1),
            RaceControlEvent(48, RaceControlState.SAFETY_CAR, 5),
        ),
        "compound_models": (
            CompoundModel(TireCompound.SOFT, -0.75, 0.080, 0.0020, (0.20,)),
            CompoundModel(TireCompound.MEDIUM, -0.25, 0.055, 0.0010, (0.40,)),
            CompoundModel(TireCompound.HARD, 0.00, 0.036, 0.0005, (0.60,)),
        ),
    },
}


class _MultiSetPlanner:
    """Adapter exposing FullRaceStrategySolver to recover_plan for 6-set inventories."""

    def __init__(self, config: FullRaceConfig, perf: CarPerformanceParameters) -> None:
        self.config = config
        self.car_performance = perf
        self.solver = FullRaceStrategySolver(config, perf)

    def recover_starting_plans(self) -> tuple[FullRacePlan, ...]:
        plans: list[FullRacePlan] = []
        for sid in ("S1", "M1", "H1"):
            if not self.config.available_inventory.contains(sid):
                continue
            act = SelectStartingTire(sid)
            init = create_initial_state(self.config, act)
            res = self.solver.solve_state(init)
            opt = StartingTireOption(act, init, res.remaining_time, res.best_action)
            plans.append(recover_plan(self, opt))
        return tuple(plans)


class HistoricalStrategyController:
    """Replays a team's actual 2026 Grand Prix pit-stop schedule."""

    def __init__(
        self,
        car_id: str,
        starting_set_id: str,
        pit_schedule: dict[int, str],
        summary: str = "",
    ) -> None:
        self._car_id = car_id
        self.starting_set_id = starting_set_id
        self.pit_schedule = dict(pit_schedule)
        self.summary = summary

    @property
    def car_id(self) -> str:
        return self._car_id

    def choose_starting_tire(self, observation: PreRaceTeamObservation) -> StartingTireDecision:
        return StartingTireDecision(
            car_id=self._car_id,
            action=SelectStartingTire(self.starting_set_id),
            reason=f"Original 2026 strategy: start on {self.starting_set_id} ({self.summary})",
        )

    def choose_pace(self, observation: CarTeamRaceObservation) -> PaceDecision:
        return PaceDecision(
            car_id=self._car_id,
            mode=DriverPaceMode.NORMAL,
            reason="Original 2026 strategy: steady Normal race pace",
        )

    def choose_pit(self, observation: SequentialPitObservation) -> PitDecision:
        race_obs = observation.race
        lap = race_obs.shared.lap
        legal = race_obs.own.legal_actions
        legal_pit_sets = {a.set_id for a in legal if isinstance(a, Pit)}
        can_stay_out = any(isinstance(a, StayOut) for a in legal)

        planned = self.pit_schedule.get(lap)
        if planned and planned in legal_pit_sets:
            return PitDecision(
                car_id=self._car_id,
                destination_set_id=planned,
                reason=f"Original 2026 strategy: pit for {planned} on lap {lap}",
            )
        if not can_stay_out and legal_pit_sets:
            fallback = sorted(legal_pit_sets)[0]
            return PitDecision(
                car_id=self._car_id,
                destination_set_id=fallback,
                reason=f"Original 2026 strategy: mandatory legal stop for {fallback}",
            )
        return PitDecision(
            car_id=self._car_id,
            destination_set_id=None,
            reason=f"Original 2026 strategy: stay out on lap {lap}",
        )


def _scaled_pit_loss(laps: int) -> float:
    """Short-race scaled green-flag pit loss (keeps 1-stop vs 2-stop meaningful)."""
    if laps <= 6:
        return 4.0
    if laps <= 8:
        return 5.5
    if laps <= 12:
        return 8.0
    return 10.0


def _team_performance(team_id: str | None) -> CarPerformanceParameters:
    if team_id and team_id in TOP_5_TEAMS_2026:
        t = TOP_5_TEAMS_2026[team_id]
        return CarPerformanceParameters(
            clean_air_pace_offset=t["clean_air_pace_offset"],
            degradation_multiplier=t["degradation_multiplier"],
            warmup_multiplier=t["warmup_multiplier"],
        )
    return CarPerformanceParameters()


def _make_config(
    laps: int,
    race_control_mode: str,
    seed: int,
    reaction_time: float,
    race_preset: str = "synthetic",
) -> FullRaceConfig:
    if race_preset in REAL_RACES:
        spec = REAL_RACES[race_preset]
        events = spec["race_control_events"] if race_control_mode != "markov" else ()
        return FullRaceConfig(
            race_name=spec["name"],
            race_laps=spec["race_laps"],
            track_base_time=spec["track_base_time"],
            pit_loss=spec["pit_loss"],
            lap_1_fuel_time_loss=spec["lap_1_fuel_time_loss"],
            compound_models=spec["compound_models"],
            tire_sets=SIX_SET_ALLOCATION,
            rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=2, allow_same_compound_stint=True),
            pace_mode_models=standard_pace_mode_models(),
            pit_reaction_time_seconds=reaction_time,
            track_interactions=TrackInteractionParameters.balanced(),
            passing=PassingParameters(PassingMode.STOCHASTIC, seed=seed + 4),
            background_traffic=BackgroundTrafficParameters(True, 0.3, 0.8, seed + 17),
            vsc_parameters=VSCParameters(pit_loss_multiplier=0.60),
            safety_car_parameters=SafetyCarParameters(pit_loss_multiplier=0.45),
            race_control_mode=(
                RaceControlMode.MARKOV if race_control_mode == "markov" else RaceControlMode.SCRIPTED
            ),
            race_control_events=events,
            race_control_seed=seed,
            markov_forecast_laps=1,
        )

    base = game_team_config(laps=laps, reaction_time=reaction_time)
    pit_loss = _scaled_pit_loss(laps)
    web_rules = RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=2, allow_same_compound_stint=True)
    vsc_params = replace(base.vsc_parameters, pit_loss_multiplier=0.60)
    sc_params = replace(base.safety_car_parameters, pit_loss_multiplier=0.45)
    if race_control_mode == "markov":
        return replace(
            base,
            tire_sets=SIX_SET_ALLOCATION,
            rules=web_rules,
            pit_loss=pit_loss,
            vsc_parameters=vsc_params,
            safety_car_parameters=sc_params,
            race_control_mode=RaceControlMode.MARKOV,
            race_control_events=(),
            race_control_seed=seed,
            markov_forecast_laps=1,
            passing=replace(base.passing, seed=seed + 4),
            background_traffic=replace(base.background_traffic, seed=seed + 17),
        )
    vsc_lap = max(2, min(laps - 1, 4 if laps <= 10 else laps // 2))
    events = (RaceControlEvent(vsc_lap, RaceControlState.VSC, 1),) if laps >= 4 else ()
    return replace(
        base,
        tire_sets=SIX_SET_ALLOCATION,
        rules=web_rules,
        pit_loss=pit_loss,
        vsc_parameters=vsc_params,
        safety_car_parameters=sc_params,
        race_control_mode=RaceControlMode.SCRIPTED,
        race_control_events=events,
        passing=replace(base.passing, seed=seed + 4),
        background_traffic=replace(base.background_traffic, seed=seed + 17),
    )


def _build_controller(
    kind: str,
    car_id: str,
    config: FullRaceConfig,
    plan: FullRacePlan,
    windows: Any,
    team_id: str | None = None,
    race_preset: str = "synthetic",
) -> Any:
    if kind == "original":
        if team_id and team_id in TOP_5_TEAMS_2026:
            strat = TOP_5_TEAMS_2026[team_id]["strategies"].get(race_preset)
            if strat:
                return HistoricalStrategyController(
                    car_id=car_id,
                    starting_set_id=strat["starting_set_id"],
                    pit_schedule=strat["pit_schedule"],
                    summary=strat["summary"],
                )
        return FixedPlanRaceController(car_id, plan, strict_wear=False)
    if kind == "fixed":
        return FixedPlanRaceController(car_id, plan, strict_wear=False)
    if kind == "reactive":
        return PlanAwareReactiveController(car_id, config, windows)
    if kind == "game":
        return GameTheoryTeamController(car_id, config, plan)
    if kind == "baseline_adaptive":
        return BaselineAdaptiveController(car_id, config, plan)
    raise ValueError(f"Unknown strategy kind: {kind}")


def _init_baseline_adaptive(ctrl: BaselineAdaptiveController, plan: FullRacePlan) -> None:
    """Initialize BaselineAdaptiveController directly from a recovered multi-set plan."""
    ctrl.plan = plan
    ctrl._payoff_history.clear()
    ctrl.adaptation_history.clear()
    ctrl._schedule = {lap.lap: lap.action for lap in plan.laps}
    ctrl._prepared_lap = None
    ctrl._needs_replan = False
    ctrl._pace_lap = None
    ctrl._own_mode = ctrl.opponent_pace_belief


def _pre_race_observations(
    config: FullRaceConfig,
    entries: tuple[CarEntry, ...],
) -> dict[str, PreRaceTeamObservation]:
    indexed = tuple(enumerate(entries))
    grid_order = sorted(indexed, key=lambda item: (item[1].initial_time_offset, item[0]))
    grid_pos = {entry.car_id: pos for pos, (_, entry) in enumerate(grid_order, start=1)}
    public_grid = tuple((item.car_id, item.initial_time_offset) for _, item in grid_order)
    return {
        entry.car_id: PreRaceTeamObservation(
            car_id=entry.car_id,
            display_name=entry.display_name,
            race_name=config.race_name,
            race_laps=config.race_laps,
            available_tire_sets=config.available_inventory.sets,
            compound_models=config.compound_models,
            car_performance=entry.performance,
            track_interactions=config.track_interactions,
            configured_grid_position=grid_pos[entry.car_id],
            initial_time_offset=entry.initial_time_offset,
            public_grid=public_grid,
        )
        for entry in entries
    }


def _pit_visible(
    observation: MultiCarRaceObservation,
    car_id: str,
    reaction_time: float,
) -> tuple[str, ...]:
    """Return car IDs ahead whose pit call is visible to car_id."""
    if not math.isfinite(reaction_time):
        return ()
    ordered = observation.shared.classification.ordered_cars
    own_cls = observation.shared.classification.for_car(car_id)
    visible: list[str] = []
    for rival in ordered:
        if rival.position >= own_cls.position:
            break
        gap = own_cls.cumulative_elapsed_time - rival.cumulative_elapsed_time
        if gap >= reaction_time - 1e-12:
            visible.append(rival.car_id)
    return tuple(visible)


class WebRaceSession:
    """Interactive 3-car F1 strategy race where the user drives Car 1."""

    def __init__(self) -> None:
        self.config: FullRaceConfig | None = None
        self.entries: tuple[CarEntry, ...] = ()
        self.environment: MultiCarRaceEnvironment | None = None
        self.plans_by_car: dict[str, dict[str, FullRacePlan]] = {}
        self.windows_by_car: dict[str, dict[str, Any]] = {}
        self.fastest_plan_by_car: dict[str, FullRacePlan] = {}
        self.car_teams: dict[str, str | None] = {}
        self.opponent_kinds: dict[str, str] = {}
        self.opponents: dict[str, Any] = {}
        self.advisors: dict[str, Any] = {}
        self.user_car_id = "1"
        self.user_starting_set_id = "S1"
        self.race_preset = "synthetic"
        self.history: list[dict[str, Any]] = []
        self._last_suggestions: list[dict[str, Any]] = []
        self._shared_solvers: dict[CarPerformanceParameters, RaceControlContinuationSolver] = {}
        self._pending_starting_position: int = 1
        self._pending_pre_obs: dict[str, PreRaceTeamObservation] = {}

    def _get_shared_solver(self, perf: CarPerformanceParameters) -> RaceControlContinuationSolver:
        assert self.config is not None
        solver = self._shared_solvers.get(perf)
        if solver is None:
            solver = RaceControlContinuationSolver(self.config, perf)
            self._shared_solvers[perf] = solver
        return solver

    def _attach_shared_cache(self, ctrl: Any) -> None:
        if self.config is None:
            return
        own_perf = ctrl.plan.car_performance
        own_shared = self._get_shared_solver(own_perf)
        neutral_shared = self._get_shared_solver(CarPerformanceParameters())
        ctrl._solver = own_shared.green_solver
        original_prepare = ctrl._prepare

        def _wrapped_prepare(observation: Any) -> Any:
            result = original_prepare(observation)
            ev = getattr(ctrl, "_evaluator", None)
            if ev is not None:
                for cid, perf in ev.performances.items():
                    ev.solvers[cid] = self._get_shared_solver(perf)
            pub_ev = getattr(ctrl, "_public_evaluator", None)
            if pub_ev is not None:
                for cid in list(pub_ev.solvers.keys()):
                    pub_ev.solvers[cid] = neutral_shared
            return result

        ctrl._prepare = _wrapped_prepare

    def prepare_grid(
        self,
        laps: int = 8,
        starting_position: int = 1,
        opponent2_strategy: str = "game",
        opponent3_strategy: str = "baseline_adaptive",
        race_control_mode: str = "scripted",
        seed: int = 0,
        reaction_time: float = 2.0,
        race_preset: str = "synthetic",
        selected_teams: list[str] | tuple[str, ...] | None = None,
        user_team_id: str | None = None,
    ) -> dict[str, Any]:
        """Compute optimal pre-race Bellman plans and return grid + tyre suggestions."""
        if race_preset in REAL_RACES:
            laps = REAL_RACES[race_preset]["race_laps"]
        else:
            race_preset = "synthetic"
            laps = max(4, min(20, int(laps)))
        self.race_preset = race_preset
        starting_position = max(1, min(3, int(starting_position)))
        seed = int(seed)
        reaction_time = max(0.0, float(reaction_time))
        if opponent2_strategy not in STRATEGY_LABELS:
            opponent2_strategy = "game"
        if opponent3_strategy not in STRATEGY_LABELS:
            opponent3_strategy = "baseline_adaptive"
        if race_preset == "synthetic":
            if opponent2_strategy == "original":
                opponent2_strategy = "fixed"
            if opponent3_strategy == "original":
                opponent3_strategy = "fixed"
        if race_control_mode not in ("scripted", "markov"):
            race_control_mode = "scripted"

        config = _make_config(laps, race_control_mode, seed, reaction_time, race_preset=race_preset)
        self.config = config
        self._shared_solvers = {}

        offsets = [0.0, 0.25, 0.40]
        user_offset = offsets.pop(starting_position - 1)

        if race_preset in REAL_RACES:
            clean_teams: list[str] = []
            for tid in (selected_teams or DEFAULT_REAL_TEAMS):
                if tid in TOP_5_TEAMS_2026 and tid not in clean_teams:
                    clean_teams.append(tid)
            for fallback in DEFAULT_REAL_TEAMS:
                if len(clean_teams) >= 3:
                    break
                if fallback not in clean_teams:
                    clean_teams.append(fallback)
            clean_teams = clean_teams[:3]
            if user_team_id not in clean_teams:
                user_team_id = clean_teams[0]
            opp_teams = [t for t in clean_teams if t != user_team_id]
            self.car_teams = {"1": user_team_id, "2": opp_teams[0], "3": opp_teams[1]}

            u_info = TOP_5_TEAMS_2026[user_team_id]
            o2_info = TOP_5_TEAMS_2026[opp_teams[0]]
            o3_info = TOP_5_TEAMS_2026[opp_teams[1]]
            entries = (
                CarEntry("1", f"You • {u_info['name']}", _team_performance(user_team_id), user_offset),
                CarEntry("2", f"{o2_info['name']} ({STRATEGY_LABELS[opponent2_strategy]})", _team_performance(opp_teams[0]), offsets[0]),
                CarEntry("3", f"{o3_info['name']} ({STRATEGY_LABELS[opponent3_strategy]})", _team_performance(opp_teams[1]), offsets[1]),
            )
        else:
            self.car_teams = {"1": None, "2": None, "3": None}
            entries = (
                CarEntry("1", "You (Car 1)", CarPerformanceParameters(), user_offset),
                CarEntry("2", f"Car 2 ({STRATEGY_LABELS[opponent2_strategy]})", CarPerformanceParameters(), offsets[0]),
                CarEntry("3", f"Car 3 ({STRATEGY_LABELS[opponent3_strategy]})", CarPerformanceParameters(), offsets[1]),
            )

        self.entries = entries
        self.opponent_kinds = {"2": opponent2_strategy, "3": opponent3_strategy}
        self.history = []
        self._pending_starting_position = starting_position
        self._pending_pre_obs = _pre_race_observations(config, entries)

        plans_cache: dict[CarPerformanceParameters, tuple[dict[str, FullRacePlan], dict[str, Any], FullRacePlan]] = {}
        self.plans_by_car = {}
        self.windows_by_car = {}
        self.fastest_plan_by_car = {}

        for entry in entries:
            if entry.car_id != self.user_car_id and self.opponent_kinds.get(entry.car_id) == "original":
                continue
            perf = entry.performance
            if perf not in plans_cache:
                planner = _MultiSetPlanner(config, perf)
                all_plans = planner.recover_starting_plans()
                rc_solver = self._get_shared_solver(perf)
                rc_solver.green_solver._cache = planner.solver._cache
                rc_solver.green_solver._compact = getattr(planner.solver, "_compact", None)
                by_set = {p.starting_tire_set_id: p for p in all_plans}
                win_by_set = {p.starting_tire_set_id: calculate_plan_pit_windows(config, p) for p in all_plans}
                fastest = min(all_plans, key=lambda p: p.predicted_total_time)
                plans_cache[perf] = (by_set, win_by_set, fastest)
            by_set, win_by_set, fastest = plans_cache[perf]
            self.plans_by_car[entry.car_id] = by_set
            self.windows_by_car[entry.car_id] = win_by_set
            self.fastest_plan_by_car[entry.car_id] = fastest

        user_plans = self.plans_by_car[self.user_car_id]
        user_fastest = self.fastest_plan_by_car[self.user_car_id]

        tyre_options = []
        for set_id in ("S1", "M1", "H1"):
            if set_id not in user_plans:
                continue
            p = user_plans[set_id]
            tyre_options.append({
                "set_id": set_id,
                "compound": p.starting_compound.value,
                "sequence": " → ".join(c.value for c in p.compound_sequence),
                "stops": len(p.pit_stops),
                "predicted_total_time": round(p.predicted_total_time, 2),
                "is_fixed_pick": set_id == user_fastest.starting_tire_set_id,
            })

        user_team_meta = None
        tid = self.car_teams.get(self.user_car_id)
        if tid and tid in TOP_5_TEAMS_2026:
            t = TOP_5_TEAMS_2026[tid]
            orig = t["strategies"].get(race_preset)
            user_team_meta = {
                "id": tid,
                "name": t["name"],
                "driver": t["driver"],
                "color": t["color"],
                "pace_offset": t["clean_air_pace_offset"],
                "deg_multiplier": t["degradation_multiplier"],
                "original_strategy": orig["summary"] if orig else None,
            }

        return {
            "laps": laps,
            "race_name": config.race_name,
            "race_preset": race_preset,
            "starting_position": starting_position,
            "user_team": user_team_meta,
            "pit_loss": {
                "green": round(config.pit_loss, 2),
                "vsc": round(config.pit_loss * config.vsc_parameters.pit_loss_multiplier, 2),
                "sc": round(config.pit_loss * config.safety_car_parameters.pit_loss_multiplier, 2),
            },
            "fixed_suggestion": {
                "set_id": user_fastest.starting_tire_set_id,
                "compound": user_fastest.starting_compound.value,
                "sequence": " → ".join(c.value for c in user_fastest.compound_sequence),
                "predicted_total_time": round(user_fastest.predicted_total_time, 2),
                "stops": len(user_fastest.pit_stops),
            },
            "tyre_options": tyre_options,
        }

    def launch(self, starting_set_id: str = "S1") -> dict[str, Any]:
        """Start Lap 1 after the user selects their starting tyre."""
        if self.config is None or not self._pending_pre_obs:
            raise RuntimeError("Grid has not been prepared. Call prepare_grid() first.")
        user_plans = self.plans_by_car[self.user_car_id]
        user_fastest = self.fastest_plan_by_car[self.user_car_id]
        if starting_set_id not in user_plans:
            starting_set_id = user_fastest.starting_tire_set_id

        self.user_starting_set_id = starting_set_id
        pre_obs = self._pending_pre_obs

        self.opponents = {}
        starting_actions: dict[str, SelectStartingTire] = {
            self.user_car_id: SelectStartingTire(starting_set_id)
        }
        for cid, kind in self.opponent_kinds.items():
            plan = self.fastest_plan_by_car.get(cid) or user_fastest
            windows = (
                self.windows_by_car[cid][plan.starting_tire_set_id]
                if cid in self.windows_by_car
                else None
            )
            ctrl = _build_controller(
                kind, cid, self.config, plan, windows,
                team_id=self.car_teams.get(cid),
                race_preset=self.race_preset,
            )
            if kind == "game":
                ctrl.plan = plan
                starting_actions[cid] = SelectStartingTire(plan.starting_tire_set_id)
                self._attach_shared_cache(ctrl)
            elif kind == "baseline_adaptive":
                _init_baseline_adaptive(ctrl, plan)
                starting_actions[cid] = SelectStartingTire(plan.starting_tire_set_id)
                self._attach_shared_cache(ctrl)
            elif kind == "reactive":
                starting_actions[cid] = SelectStartingTire(plan.starting_tire_set_id)
            else:
                decision = ctrl.choose_starting_tire(pre_obs[cid])
                starting_actions[cid] = decision.action
            self.opponents[cid] = ctrl

        user_plan = user_plans[starting_set_id]
        user_windows = self.windows_by_car[self.user_car_id][starting_set_id]
        self.advisors = {}
        for kind in ("fixed", "reactive", "game", "baseline_adaptive"):
            ctrl = _build_controller(kind, self.user_car_id, self.config, user_plan, user_windows)
            if kind == "game":
                ctrl.plan = user_plan
                self._attach_shared_cache(ctrl)
            elif kind == "baseline_adaptive":
                _init_baseline_adaptive(ctrl, user_plan)
                self._attach_shared_cache(ctrl)
            else:
                try:
                    ctrl.choose_starting_tire(pre_obs[self.user_car_id])
                except Exception:
                    pass
            self.advisors[kind] = ctrl

        self.environment = MultiCarRaceEnvironment(self.config, self.entries)
        obs = self.environment.reset(starting_actions)
        self._last_suggestions = self._compute_suggestions(obs)
        return self._serialize_state(obs)

    def start(
        self,
        laps: int = 8,
        starting_set_id: str = "S1",
        opponent2_strategy: str = "game",
        opponent3_strategy: str = "baseline_adaptive",
        race_control_mode: str = "scripted",
        seed: int = 0,
        reaction_time: float = 2.0,
        starting_position: int = 1,
        race_preset: str = "synthetic",
        selected_teams: list[str] | tuple[str, ...] | None = None,
        user_team_id: str | None = None,
    ) -> dict[str, Any]:
        self.prepare_grid(
            laps=laps,
            starting_position=starting_position,
            opponent2_strategy=opponent2_strategy,
            opponent3_strategy=opponent3_strategy,
            race_control_mode=race_control_mode,
            seed=seed,
            reaction_time=reaction_time,
            race_preset=race_preset,
            selected_teams=selected_teams,
            user_team_id=user_team_id,
        )
        return self.launch(starting_set_id=starting_set_id)

    def _compute_suggestions(self, snapshot: MultiCarRaceObservation) -> list[dict[str, Any]]:
        if snapshot.shared.finished:
            return []
        own_obs = snapshot.for_car(self.user_car_id)
        lap = snapshot.shared.lap
        seq_obs = SequentialPitObservation(own_obs, ())

        available_sets = {s.set_id: s.compound.value for s in self.config.available_inventory.sets} if self.config else {}
        suggestions: list[dict[str, Any]] = []

        for kind in ("fixed", "reactive", "game", "baseline_adaptive"):
            ctrl = self.advisors[kind]
            label = STRATEGY_LABELS[kind]
            desc = STRATEGY_DESCRIPTIONS[kind]
            action_kind = "STAY_OUT"
            suggested_pace = "NORMAL"
            suggested_set = None
            reason = ""
            expected_pos = None
            expected_time = None
            note = None

            try:
                if kind == "fixed":
                    plan_lap = ctrl.plan.laps[lap - 1]
                    act = plan_lap.action
                    suggested_pace = act.mode.value
                    if isinstance(act, Pit):
                        action_kind = "PIT"
                        suggested_set = act.set_id
                        reason = f"Pre-race optimal plan pits on lap {lap}."
                    else:
                        action_kind = "STAY_OUT"
                        reason = f"Pre-race optimal plan stays out on lap {lap}."
                    if own_obs.own.public.current_compound != plan_lap.compound:
                        note = "You have deviated from the pre-race fixed plan."
                elif kind == "reactive":
                    pace_dec = ctrl.choose_pace(own_obs)
                    suggested_pace = pace_dec.mode.value
                    pit_dec = ctrl.choose_pit(seq_obs)
                    if pit_dec.destination_set_id is not None:
                        action_kind = "PIT"
                        suggested_set = pit_dec.destination_set_id
                    else:
                        action_kind = "STAY_OUT"
                    reason = pit_dec.reason
                elif kind in ("game", "baseline_adaptive"):
                    pace_dec = ctrl.choose_pace(own_obs)
                    suggested_pace = pace_dec.mode.value
                    pit_dec = ctrl.choose_pit(seq_obs)
                    if pit_dec.destination_set_id is not None:
                        action_kind = "PIT"
                        suggested_set = pit_dec.destination_set_id
                    else:
                        action_kind = "STAY_OUT"
                    if hasattr(ctrl, "payoff_history") and ctrl.payoff_history:
                        analysis = ctrl.payoff_history[-1]
                        selected_eval = next(
                            (e for e in analysis.evaluations if e.action == analysis.selected_action),
                            None,
                        )
                        if selected_eval is not None:
                            expected_pos = round(selected_eval.outcome.position_for(self.user_car_id), 2)
                            expected_time = round(selected_eval.outcome.time_for(self.user_car_id), 2)
                    if kind == "game":
                        reason = (
                            f"Joint 3-car forecast favors "
                            f"{'pitting' if action_kind == 'PIT' else 'staying out'} "
                            f"at {suggested_pace} pace."
                        )
                    else:
                        reason = (
                            f"Baseline gate recommends "
                            f"{'pitting' if action_kind == 'PIT' else 'staying out'} "
                            f"at {suggested_pace} pace."
                        )
                        if hasattr(ctrl, "adaptation_history") and ctrl.adaptation_history:
                            last = ctrl.adaptation_history[-1]
                            if last.get("follows_baseline"):
                                note = "Within threshold — sticks with baseline schedule."
                            else:
                                note = "Beats baseline past threshold — deviates."
            except PlanDeviationError:
                plan_lap = self.plans_by_car[self.user_car_id][self.user_starting_set_id].laps[lap - 1]
                act = plan_lap.action
                action_kind = "PIT" if isinstance(act, Pit) else "STAY_OUT"
                suggested_pace = act.mode.value
                suggested_set = act.set_id if isinstance(act, Pit) else None
                reason = "Off original plan; showing reference action for this lap."
                note = "You have deviated from the pre-race plan."
            except Exception as exc:
                reason = f"Suggestion unavailable on this state: {exc}"

            suggestions.append({
                "kind": kind,
                "label": label,
                "description": desc,
                "recommendation": action_kind,
                "suggested_pace": suggested_pace.upper(),
                "suggested_set_id": suggested_set,
                "suggested_compound": available_sets.get(suggested_set) if suggested_set else None,
                "reason": reason,
                "note": note,
                "expected_position": expected_pos,
                "expected_time": expected_time,
            })
        return suggestions

    def step(self, pit_set_id: str | None = None, pace_mode: str = "NORMAL") -> dict[str, Any]:
        if self.environment is None or self.config is None:
            raise RuntimeError("Race has not been started.")
        snapshot = self.environment.observe()
        if snapshot.shared.finished:
            return self._serialize_state(snapshot)

        try:
            user_pace = DriverPaceMode(pace_mode.strip().title())
        except ValueError:
            user_pace = DriverPaceMode.NORMAL

        if pit_set_id is not None and pit_set_id.strip():
            user_action: RaceAction = Pit(pit_set_id.strip(), user_pace)
        else:
            user_action = StayOut(user_pace)

        own_state = self.environment.state.cars[0].strategy_state
        legal = legal_race_actions(self.config, own_state)

        # Enforce mandatory pit onto a different compound on the last pit-eligible lap (race_laps - 1)
        # if the 2-compound rule has not yet been satisfied.
        last_pit_lap = self.config.race_laps - 1
        needs_distinct = len(own_state.compounds_used) < self.config.rules.minimum_distinct_dry_compounds
        needs_final_pit = snapshot.shared.lap == last_pit_lap and needs_distinct
        is_last_allowed_stop = own_state.stops_completed >= self.config.rules.maximum_stops - 1
        if needs_final_pit:
            if not isinstance(user_action, Pit):
                raise ValueError(
                    f"Lap {last_pit_lap} is the last lap to pit: you have only used 1 compound and must pit for a different compound."
                )
            if self._compound_for_set(user_action.set_id) in own_state.compounds_used:
                raise ValueError(
                    "Mandatory compound rule: you must fit a compound you have not yet used in this race."
                )
        elif isinstance(user_action, Pit) and needs_distinct and is_last_allowed_stop:
            if self._compound_for_set(user_action.set_id) in own_state.compounds_used:
                raise ValueError(
                    "This is your final allowed pit stop: you must fit a different compound to satisfy the 2-compound rule."
                )

        if user_action not in legal:
            raise ValueError(
                f"Illegal action on lap {snapshot.shared.lap}: "
                f"{'PIT ' + pit_set_id if pit_set_id else 'STAY OUT'} ({user_pace.value}). "
                f"Check compound rule / max stops / available tyre sets."
            )

        pace_modes: dict[str, DriverPaceMode] = {self.user_car_id: user_pace}
        for cid, ctrl in self.opponents.items():
            opp_obs = snapshot.for_car(cid)
            pace_dec = ctrl.choose_pace(opp_obs)
            pace_modes[cid] = pace_dec.mode

        ordered = snapshot.shared.classification.ordered_cars
        committed: dict[str, PublicCommittedPitDecision] = {}
        final_actions: dict[str, RaceAction] = {}

        for classified in ordered:
            cid = classified.car_id
            if cid == self.user_car_id:
                final_actions[cid] = user_action
                committed[cid] = PublicCommittedPitDecision(
                    car_id=cid,
                    position=classified.position,
                    pits=isinstance(user_action, Pit),
                    destination_compound=(
                        self._compound_for_set(user_action.set_id)
                        if isinstance(user_action, Pit)
                        else None
                    ),
                )
            else:
                visible_ids = _pit_visible(snapshot, cid, self.config.pit_reaction_time_seconds)
                visible_prior = tuple(committed[vid] for vid in visible_ids if vid in committed)
                seq_obs = SequentialPitObservation(snapshot.for_car(cid), visible_prior)
                pit_dec = self.opponents[cid].choose_pit(seq_obs)
                if pit_dec.destination_set_id is not None:
                    act: RaceAction = Pit(pit_dec.destination_set_id, pace_modes[cid])
                    dest_comp = self._compound_for_set(pit_dec.destination_set_id)
                else:
                    act = StayOut(pace_modes[cid])
                    dest_comp = None
                final_actions[cid] = act
                committed[cid] = PublicCommittedPitDecision(
                    car_id=cid,
                    position=classified.position,
                    pits=isinstance(act, Pit),
                    destination_compound=dest_comp,
                )

        lap_result = self.environment.step(final_actions)
        new_obs = self.environment.observe()

        car_summaries = []
        for car_res in lap_result.car_results:
            act = car_res.record.action
            cls = lap_result.ending_classification.for_car(car_res.car_id)
            car_summaries.append({
                "car_id": car_res.car_id,
                "display_name": cls.display_name,
                "is_user": car_res.car_id == self.user_car_id,
                "action": "PIT" if isinstance(act, Pit) else "STAY_OUT",
                "set_id": act.set_id if isinstance(act, Pit) else None,
                "compound_after": car_res.record.resulting_state.current_tire.compound.value,
                "pace": act.mode.value.upper(),
                "lap_time": round(car_res.record.total_time, 3),
                "position": cls.position,
                "position_change": cls.position_change,
                "gap_to_leader": round(cls.gap_to_leader, 3),
                "retired": cls.retired,
            })

        events = []
        rc_state = (
            lap_result.car_results[0].record.race_control_state
            if lap_result.car_results
            else lap_result.observation.shared.race_control.state
        )
        if rc_state != RaceControlState.GREEN:
            events.append(f"Race Control: {rc_state.value}")
        for pass_event in lap_result.passing_outcomes:
            if getattr(pass_event, "succeeded", False):
                events.append(f"Overtake: Car {pass_event.attacker_id} passed Car {pass_event.defender_id}")

        self.history.append({
            "lap": lap_result.completed_lap,
            "race_control": rc_state.value,
            "cars": car_summaries,
            "events": events,
        })

        self._last_suggestions = self._compute_suggestions(new_obs)
        return self._serialize_state(new_obs)

    def _compound_for_set(self, set_id: str) -> TireCompound:
        assert self.config is not None
        for tset in self.config.available_inventory.sets:
            if tset.set_id == set_id:
                return tset.compound
        raise ValueError(f"Unknown tyre set: {set_id}")

    def _serialize_state(self, snapshot: MultiCarRaceObservation) -> dict[str, Any]:
        assert self.environment is not None and self.config is not None
        shared = snapshot.shared
        own_obs = snapshot.for_car(self.user_car_id)
        runtime_state = self.environment.state
        own_runtime = next(c for c in runtime_state.cars if c.car_id == self.user_car_id)
        own_strategy = own_runtime.strategy_state

        current_set_id = own_strategy.current_tire.set_id
        legal_actions = legal_race_actions(self.config, own_strategy)
        legal_pit_sets = sorted({a.set_id for a in legal_actions if isinstance(a, Pit)})
        can_stay_out = any(isinstance(a, StayOut) for a in legal_actions)

        # Mandatory pit enforcement on the last pit-eligible lap (race_laps - 1) if user
        # hasn't satisfied the 2-compound rule yet: disable STAY OUT and show ONLY unused compounds.
        last_pit_lap = self.config.race_laps - 1
        needs_distinct = len(own_strategy.compounds_used) < self.config.rules.minimum_distinct_dry_compounds
        mandatory_final_pit = (
            not shared.finished
            and shared.lap == last_pit_lap
            and needs_distinct
        )
        is_last_allowed_stop = own_strategy.stops_completed >= self.config.rules.maximum_stops - 1
        must_pick_new_compound = mandatory_final_pit or (needs_distinct and is_last_allowed_stop)
        if mandatory_final_pit:
            can_stay_out = False

        # Present at most one fresh set per compound in Soft -> Medium -> Hard order
        compound_order = {"Soft": 0, "Medium": 1, "Hard": 2}
        available_pit_options = []
        seen_compounds: set[str] = set()
        for tset in sorted(
            self.config.available_inventory.sets,
            key=lambda t: (compound_order.get(t.compound.value, 9), t.set_id),
        ):
            if tset.set_id not in legal_pit_sets:
                continue
            if must_pick_new_compound and tset.compound in own_strategy.compounds_used:
                continue
            comp_name = tset.compound.value
            if comp_name in seen_compounds:
                continue
            seen_compounds.add(comp_name)
            available_pit_options.append({
                "set_id": tset.set_id,
                "compound": comp_name,
            })

        comp_by_id = {c.car_id: c for c in own_obs.competitors}
        cars = []
        for cls in shared.classification.ordered_cars:
            is_user = cls.car_id == self.user_car_id
            tid = self.car_teams.get(cls.car_id)
            team_info = TOP_5_TEAMS_2026.get(tid) if tid else None
            if is_user:
                compound = own_strategy.current_tire.compound.value
                stint_laps = own_strategy.current_tire_age
                stops = own_strategy.stops_completed
                own_wear_laps = round(own_strategy.effective_wear_units / WEAR_UNITS_PER_NORMAL_LAP, 2)
                last_lap_time = round(own_runtime.lap_history[-1].total_time, 3) if own_runtime.lap_history else None
                last_was_pit = isinstance(own_runtime.lap_history[-1].action, Pit) if own_runtime.lap_history else False
                compounds_used = sorted(c.value for c in own_strategy.compounds_used)
                legal_finish = (
                    len(own_strategy.compounds_used) >= self.config.rules.minimum_distinct_dry_compounds
                    and own_strategy.stops_completed <= self.config.rules.maximum_stops
                )
            else:
                pub = comp_by_id[cls.car_id]
                compound = pub.current_compound.value
                stint_laps = pub.tire_stint_laps
                stops = pub.stops_completed
                own_wear_laps = None
                last_lap_time = round(pub.last_lap_time, 3) if pub.last_lap_time is not None else None
                last_was_pit = pub.last_lap_was_pit
                compounds_used = []
                legal_finish = None

            cars.append({
                "car_id": cls.car_id,
                "display_name": cls.display_name,
                "short_name": team_info["short_name"] if team_info else ("YOU" if is_user else f"C{cls.car_id}"),
                "team_color": team_info["color"] if team_info else None,
                "is_user": is_user,
                "position": cls.position,
                "position_change": cls.position_change,
                "gap_to_leader": round(cls.gap_to_leader, 3),
                "gap_to_ahead": round(cls.gap_to_car_ahead, 3) if cls.gap_to_car_ahead is not None else None,
                "total_time": round(cls.cumulative_elapsed_time, 3),
                "compound": compound,
                "stint_laps": stint_laps,
                "stops": stops,
                "wear_laps": own_wear_laps,
                "last_lap_time": last_lap_time,
                "last_was_pit": last_was_pit,
                "retired": cls.retired,
                "strategy_kind": "user" if is_user else self.opponent_kinds.get(cls.car_id, "unknown"),
                "compounds_used": compounds_used,
                "legal_finish": legal_finish,
            })

        return {
            "lap": shared.lap,
            "race_laps": shared.race_laps,
            "race_name": self.config.race_name,
            "finished": shared.finished,
            "race_control": shared.race_control.state.value,
            "pit_loss": {
                "green": round(self.config.pit_loss, 2),
                "vsc": round(self.config.pit_loss * self.config.vsc_parameters.pit_loss_multiplier, 2),
                "sc": round(self.config.pit_loss * self.config.safety_car_parameters.pit_loss_multiplier, 2),
            },
            "cars": cars,
            "own_controls": {
                "current_set_id": current_set_id,
                "can_stay_out": can_stay_out,
                "mandatory_final_pit": mandatory_final_pit,
                "pit_options": available_pit_options,
                "used_compounds": sorted(c.value for c in own_strategy.compounds_used),
                "min_distinct_compounds": self.config.rules.minimum_distinct_dry_compounds,
                "max_stops": self.config.rules.maximum_stops,
                "stops_completed": own_strategy.stops_completed,
            },
            "suggestions": [] if shared.finished else self._last_suggestions,
            "history": self.history,
        }
