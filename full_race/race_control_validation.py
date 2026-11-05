"""Executable Phase 4 validation scenarios for race-control behavior."""

from dataclasses import dataclass, replace

from full_race.controllers import ControlledRaceResult, MultiCarRaceRunner, RaceControlAdaptiveController
from full_race.models import (
    CompoundModel, FullRaceConfig, Pit, RaceControlEvent, RaceControlState,
    RaceControlMode, RaceRules, TireSet,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import FullRacePlan, recover_all_plans
from full_race.race_control_strategy import RaceControlContinuationSolver
from full_race.race_control import RaceControlDirector
from models import TireCompound


@dataclass(frozen=True)
class PhaseFourScenarioResult:
    """One deterministic scripted race and its validation evidence."""

    name: str
    event_description: str
    result: ControlledRaceResult
    base_plan: FullRacePlan
    important_laps: tuple[int, ...]


@dataclass(frozen=True)
class PhaseFourValidationReport:
    """Complete deterministic Phase 4 scripted-scenario gate."""

    scenarios: tuple[PhaseFourScenarioResult, ...]
    markov_seeds: tuple[int, ...]


def phase_four_validation_config() -> FullRaceConfig:
    """Return a transparent short race designed to expose control effects."""
    return FullRaceConfig(
        race_name="Phase 4 Race-Control Validation",
        race_laps=50,
        track_base_time=90.0,
        pit_loss=20.0,
        lap_1_fuel_time_loss=2.8,
        compound_models=(
            CompoundModel(TireCompound.SOFT, -0.65, 0.10, 0.008, (0.15,)),
            CompoundModel(TireCompound.MEDIUM, 0.0, 0.055, 0.004, (0.45, 0.10)),
            CompoundModel(TireCompound.HARD, 0.55, 0.030, 0.002, (0.90, 0.30)),
        ),
        tire_sets=(
            TireSet("S1", TireCompound.SOFT),
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("H1", TireCompound.HARD),
        ),
        rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=2),
    )


def _best_base_plan(config: FullRaceConfig) -> FullRacePlan:
    return recover_all_plans(FullRaceOptimizer(config)).best_plan


def _run(config: FullRaceConfig, base_plan: FullRacePlan, solver):
    entries = (
        CarEntry("first", "First Car", initial_time_offset=0.0),
        CarEntry("second", "Second Car", initial_time_offset=4.0),
        CarEntry("third", "Third Car", initial_time_offset=9.0),
    )
    controllers = tuple(
        RaceControlAdaptiveController(entry.car_id, config, base_plan, solver)
        for entry in entries
    )
    result = MultiCarRaceRunner(
        MultiCarRaceEnvironment(config, entries), controllers
    ).run_to_finish()
    return result, controllers


def _validate_scenario(name, description, config, base_plan, important_laps):
    solver = RaceControlContinuationSolver(config, base_plan.car_performance)
    first, controllers = _run(config, base_plan, solver)
    second, _ = _run(config, base_plan, solver)
    if first != second:
        raise AssertionError(f"{name}: scripted replay was not deterministic")
    if not all(record.legal for record in first.decision_log):
        raise AssertionError(f"{name}: controller produced an illegal action")
    if not all(result.legal_finish for _, result in first.environment_result.cars):
        raise AssertionError(f"{name}: at least one car did not finish legally")

    for controller in controllers:
        if len(controller.decision_history) != config.race_laps:
            raise AssertionError(f"{name}: incomplete adaptive decision history")
        for decision in controller.decision_history:
            selected = next(
                item for item in decision.evaluations
                if item.action == decision.selected_action
            )
            minimum = min(item.expected_total_time for item in decision.evaluations)
            if abs(selected.expected_total_time - minimum) > 1e-9:
                raise AssertionError(f"{name}: controller did not choose minimum cost")

    expected = {
        lap: config.race_control_status(lap).state
        for lap in range(1, config.race_laps + 1)
    }
    for record in first.decision_log:
        if record.lap is not None and record.race_control_state is not expected[record.lap]:
            raise AssertionError(f"{name}: incorrect public control state")
        if isinstance(record.action, Pit):
            multiplier = 1.0
            if record.race_control_state is RaceControlState.VSC:
                multiplier = config.vsc_parameters.pit_loss_multiplier
            elif record.race_control_state is RaceControlState.SAFETY_CAR:
                multiplier = config.safety_car_parameters.pit_loss_multiplier
            if abs((record.pit_loss or 0.0) - config.pit_loss * multiplier) > 1e-9:
                raise AssertionError(f"{name}: incorrect state-specific pit loss")

    safety_events = tuple(
        event for event in config.race_control_events
        if event.state is RaceControlState.SAFETY_CAR
    )
    if safety_events:
        event = safety_events[0]
        final_sc = first.environment_result.shared_lap_history[event.end_lap - 1]
        gaps = tuple(
            car.gap_to_car_ahead
            for car in final_sc.ending_classification.ordered_cars[1:]
        )
        if any(abs(gap - config.safety_car_parameters.queue_gap) > 1e-9 for gap in gaps):
            raise AssertionError(f"{name}: Safety Car did not form its final queue")
        if event.end_lap < config.race_laps:
            restart = tuple(
                record for record in first.decision_log
                if record.lap == event.end_lap + 1
            )
            if not restart or not all(record.is_restart for record in restart):
                raise AssertionError(f"{name}: first green lap was not a restart")

    return PhaseFourScenarioResult(
        name, description, first, base_plan, important_laps
    )


def validate_phase_four_scenarios() -> PhaseFourValidationReport:
    """Run and assert the fixed Phase 4 integration games."""
    base = phase_four_validation_config()
    base_plan = _best_base_plan(base)
    definitions = (
        ("Green baseline", "No race-control event", (), (1, *base_plan.pit_laps, 50)),
        ("Early VSC", "VSC on laps 10-11", (RaceControlEvent(10, RaceControlState.VSC, 2),), (9, 10, 11, 12, 50)),
        ("Pit-window VSC", "VSC on lap 19", (RaceControlEvent(19, RaceControlState.VSC, 1),), (18, 19, 20, 50)),
        ("Early Safety Car", "Safety Car on laps 10-13; lap 14 restart", (RaceControlEvent(10, RaceControlState.SAFETY_CAR, 4),), (9, 10, 13, 14, 50)),
        ("Late Safety Car", "Safety Car on laps 42-45; lap 46 restart", (RaceControlEvent(42, RaceControlState.SAFETY_CAR, 4),), (41, 42, 45, 46, 50)),
    )
    scenarios = tuple(
        _validate_scenario(
            name, description, replace(base, race_control_events=events),
            base_plan, tuple(dict.fromkeys(important_laps)),
        )
        for name, description, events, important_laps in definitions
    )
    markov_seeds = (17, 91, 2026)
    for seed in markov_seeds:
        config = replace(
            base,
            race_control_mode=RaceControlMode.MARKOV,
            race_control_seed=seed,
        )
        sequences = []
        for _ in range(2):
            director = RaceControlDirector(config)
            statuses = [director.reset()]
            for _lap in range(2, config.race_laps + 1):
                statuses.append(director.advance_after_lap())
            sequences.append(tuple(statuses))
        if sequences[0] != sequences[1]:
            raise AssertionError(f"Markov seed {seed} was not reproducible")
    return PhaseFourValidationReport(scenarios, markov_seeds)


def _action_name(action) -> str:
    return f"Pit {action.set_id}" if isinstance(action, Pit) else "Stay Out"


def format_phase_four_validation(report: PhaseFourValidationReport) -> str:
    """Format important laps from each fixed scenario for human inspection."""
    lines = ["PHASE 4 SCRIPTED RACE-CONTROL VALIDATION", ""]
    for scenario in report.scenarios:
        race = scenario.result.environment_result
        first_result = race.for_car("first")
        actual_pits = tuple(
            record.lap for record in first_result.lap_history
            if isinstance(record.action, Pit)
        )
        lines.extend((
            f"{scenario.name}: PASS",
            f"  Event: {scenario.event_description}",
            f"  Base plan: {scenario.base_plan.starting_compound.value}, pits {scenario.base_plan.pit_laps or 'none'}",
            f"  First Car actual pits: {actual_pits or 'none'}",
            f"  First Car finish time: {first_result.total_time:.3f}s",
            "  Important laps:",
        ))
        for record in scenario.result.decision_log:
            if record.car_id != "first" or record.lap not in scenario.important_laps:
                continue
            flags = []
            if record.race_control_ending_this_lap:
                flags.append("ENDING")
            if record.is_restart:
                flags.append("RESTART")
            suffix = f" ({', '.join(flags)})" if flags else ""
            lines.append(
                f"    L{record.lap}: {record.race_control_state.value}{suffix}; "
                f"{_action_name(record.action)}; lap={record.lap_time:.3f}s; "
                f"pit loss={record.pit_loss:.3f}s; P{record.position_before}->P{record.position_after}"
            )
        lines.append("")
    lines.append(
        f"Seeded Markov replay: PASS (seeds {report.markov_seeds})"
    )
    lines.append(f"Completion gate: PASS ({len(report.scenarios)} deterministic scenarios)")
    return "\n".join(lines)
