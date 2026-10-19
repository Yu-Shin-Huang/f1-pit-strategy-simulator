"""Isolated pace-based pit-window sensitivity for exact strategy families."""

import math
from dataclasses import dataclass

from full_race.models import SelectStartingTire, create_initial_state
from full_race.plan import FamilyPlanCollection, FullRacePlan, build_plan_from_actions
from full_race.solver import FixedPitScheduleStrategySolver
from full_race.terminal import is_terminal
from full_race.transitions import transition
from models import TireCompound


@dataclass(frozen=True)
class PitWindowThresholds:
    """Maximum race-time losses accepted by the two reported windows."""

    narrow_seconds: float = 0.25
    broad_seconds: float = 1.0

    def __post_init__(self) -> None:
        if not all(
            math.isfinite(value) and value >= 0
            for value in (self.narrow_seconds, self.broad_seconds)
        ):
            raise ValueError("pit-window thresholds must be finite and non-negative")
        if self.narrow_seconds > self.broad_seconds:
            raise ValueError("narrow threshold cannot exceed broad threshold")


@dataclass(frozen=True)
class PitLapEvaluation:
    """One legal complete-race plan with the selected stop forced to one lap."""

    candidate_lap: int
    predicted_total_time: float
    time_delta_to_best: float
    plan: FullRacePlan


@dataclass(frozen=True)
class StopPitWindow:
    """Timing sensitivity for one stop while every other stop remains fixed."""

    stop_number: int
    from_compound: TireCompound
    to_compound: TireCompound
    reference_lap: int
    optimal_lap: int
    narrow_laps: tuple[int, ...]
    broad_laps: tuple[int, ...]
    evaluations: tuple[PitLapEvaluation, ...]


@dataclass(frozen=True)
class StrategyPitWindows:
    """Pit windows for every stop in one fixed compound family."""

    family: tuple[TireCompound, ...]
    reference_plan: FullRacePlan
    stops: tuple[StopPitWindow, ...]


@dataclass(frozen=True)
class PitWindowCollection:
    """Pit-window reports for the selected best family plans."""

    thresholds: PitWindowThresholds
    strategies: tuple[StrategyPitWindows, ...]


def _solve_fixed_schedule(
    reference_plan: FullRacePlan,
    schedule: tuple[tuple[int, str], ...],
    config,
) -> FullRacePlan | None:
    starting_action = SelectStartingTire(reference_plan.starting_tire_set_id)
    state = create_initial_state(config, starting_action)
    solver = FixedPitScheduleStrategySolver(
        config,
        schedule,
        reference_plan.car_performance,
    )
    initial_result = solver.solve_state(state)
    if not math.isfinite(initial_result.remaining_time):
        return None

    actions = []
    while not is_terminal(config, state):
        result = solver.solve_state(state)
        if result.best_action is None:
            return None
        actions.append(result.best_action)
        state = transition(
            config,
            state,
            result.best_action,
            reference_plan.car_performance,
        ).next_state
    return build_plan_from_actions(
        config,
        starting_action,
        tuple(actions),
        reference_plan.car_performance,
        initial_result.remaining_time,
    )


def _contiguous_window(
    evaluations: tuple[PitLapEvaluation, ...],
    optimal_lap: int,
    threshold: float,
) -> tuple[int, ...]:
    by_lap = {item.candidate_lap: item for item in evaluations}
    accepted = [optimal_lap]
    lap = optimal_lap - 1
    while lap in by_lap and by_lap[lap].time_delta_to_best <= threshold + 1e-9:
        accepted.append(lap)
        lap -= 1
    lap = optimal_lap + 1
    while lap in by_lap and by_lap[lap].time_delta_to_best <= threshold + 1e-9:
        accepted.append(lap)
        lap += 1
    return tuple(sorted(accepted))


def calculate_plan_pit_windows(
    config,
    reference_plan: FullRacePlan,
    thresholds: PitWindowThresholds | None = None,
) -> StrategyPitWindows:
    """Move each stop independently and re-optimize modes for every timing."""
    limits = thresholds or PitWindowThresholds()
    original_schedule = tuple(
        (stop.pit_lap, stop.to_tire_set_id) for stop in reference_plan.pit_stops
    )
    windows = []

    for index, stop in enumerate(reference_plan.pit_stops):
        lower = original_schedule[index - 1][0] + 1 if index else 1
        upper = (
            original_schedule[index + 1][0] - 1
            if index + 1 < len(original_schedule)
            else config.race_laps - 1
        )
        candidate_plans: list[tuple[int, FullRacePlan]] = []
        for candidate_lap in range(lower, upper + 1):
            schedule = list(original_schedule)
            schedule[index] = (candidate_lap, stop.to_tire_set_id)
            plan = _solve_fixed_schedule(reference_plan, tuple(schedule), config)
            if plan is not None:
                candidate_plans.append((candidate_lap, plan))
        if not candidate_plans:
            raise ValueError(f"stop {index + 1} has no legal candidate timing")

        best_time = min(plan.predicted_total_time for _, plan in candidate_plans)
        best_candidates = [
            lap
            for lap, plan in candidate_plans
            if math.isclose(plan.predicted_total_time, best_time, abs_tol=1e-9)
        ]
        optimal_lap = min(
            best_candidates,
            key=lambda lap: (abs(lap - stop.pit_lap), lap),
        )
        evaluations = tuple(
            PitLapEvaluation(
                candidate_lap=lap,
                predicted_total_time=plan.predicted_total_time,
                time_delta_to_best=max(0.0, plan.predicted_total_time - best_time),
                plan=plan,
            )
            for lap, plan in candidate_plans
        )
        windows.append(
            StopPitWindow(
                stop_number=index + 1,
                from_compound=stop.from_compound,
                to_compound=stop.to_compound,
                reference_lap=stop.pit_lap,
                optimal_lap=optimal_lap,
                narrow_laps=_contiguous_window(
                    evaluations, optimal_lap, limits.narrow_seconds
                ),
                broad_laps=_contiguous_window(
                    evaluations, optimal_lap, limits.broad_seconds
                ),
                evaluations=evaluations,
            )
        )
    return StrategyPitWindows(
        family=reference_plan.compound_sequence,
        reference_plan=reference_plan,
        stops=tuple(windows),
    )


def calculate_family_pit_windows(
    config,
    families: FamilyPlanCollection,
    thresholds: PitWindowThresholds | None = None,
) -> PitWindowCollection:
    """Calculate isolated windows for the best plan in every selected family."""
    limits = thresholds or PitWindowThresholds()
    return PitWindowCollection(
        thresholds=limits,
        strategies=tuple(
            calculate_plan_pit_windows(config, ranked.plan, limits)
            for ranked in families.plans
        ),
    )


def _lap_range(laps: tuple[int, ...]) -> str:
    if not laps:
        return "None"
    if len(laps) == 1:
        return str(laps[0])
    return f"{laps[0]}-{laps[-1]}"


def format_pit_windows(collection: PitWindowCollection) -> str:
    """Return a concise family-by-family timing-sensitivity report."""
    lines = ["PACE-BASED PIT WINDOWS", ""]
    for strategy in collection.strategies:
        lines.append(" -> ".join(compound.value for compound in strategy.family))
        for stop in strategy.stops:
            lines.extend(
                [
                    f"  Stop {stop.stop_number}: {stop.from_compound.value} -> "
                    f"{stop.to_compound.value}",
                    f"    Target lap: {stop.optimal_lap} "
                    f"(reference {stop.reference_lap})",
                    f"    Narrow <= {collection.thresholds.narrow_seconds:.2f} s: "
                    f"{_lap_range(stop.narrow_laps)}",
                    f"    Broad  <= {collection.thresholds.broad_seconds:.2f} s: "
                    f"{_lap_range(stop.broad_laps)}",
                ]
            )
        lines.append("")
    lines.append(
        "Windows measure isolated single-car elapsed time; they are not "
        "tactical restrictions against a rival."
    )
    return "\n".join(lines)
