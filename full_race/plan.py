"""Recover and format complete plans from the cached Bellman policy."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    Pit,
    RaceAction,
    StayOut,
    StrategyState,
)
from full_race.optimizer import (
    FullRaceOptimizer,
    StartingTireOptimization,
    StartingTireOption,
)
from full_race.physics import LapTimeBreakdown
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.transitions import transition
from models import TireCompound


@dataclass(frozen=True)
class PlannedLap:
    """Exact tire, action, and time charged for one racing lap."""

    lap: int
    tire_set_id: str
    compound: TireCompound
    tire_age_at_start: int
    effective_wear_units_at_start: int
    warmup_step: int
    action: RaceAction
    time_breakdown: LapTimeBreakdown
    pit_loss: float
    cumulative_time: float

    @property
    def total_time(self) -> float:
        return self.time_breakdown.total_time + self.pit_loss


@dataclass(frozen=True)
class PlannedPitStop:
    """One end-of-lap compound change in the recovered policy."""

    pit_lap: int
    from_tire_set_id: str
    from_compound: TireCompound
    to_tire_set_id: str
    to_compound: TireCompound
    pit_loss: float
    new_tire_starts_on_lap: int


@dataclass(frozen=True)
class PlannedStint:
    """Consecutive racing laps completed on one physical tire set."""

    tire_set_id: str
    compound: TireCompound
    start_lap: int
    end_lap: int
    laps_completed: int
    initial_tire_age: int
    final_tire_age: int
    total_time: float
    degradation_loss: float
    warmup_loss: float


@dataclass(frozen=True)
class RaceTimeSummary:
    """Additive components of a complete predicted race time."""

    track_base_time: float
    fuel_penalty: float
    compound_pace_offset: float
    car_pace_offset: float
    driver_mode_adjustment: float
    degradation_loss: float
    warmup_loss: float
    pit_loss: float

    @property
    def total_time(self) -> float:
        return (
            self.track_base_time
            + self.fuel_penalty
            + self.compound_pace_offset
            + self.car_pace_offset
            + self.driver_mode_adjustment
            + self.degradation_loss
            + self.warmup_loss
            + self.pit_loss
        )


@dataclass(frozen=True)
class FullRacePlan:
    """One exact conditional optimum for a selected starting tire."""

    starting_tire_set_id: str
    starting_compound: TireCompound
    car_performance: CarPerformanceParameters
    predicted_total_time: float
    laps: tuple[PlannedLap, ...]
    stints: tuple[PlannedStint, ...]
    pit_stops: tuple[PlannedPitStop, ...]
    compounds_used: frozenset[TireCompound]
    final_state: StrategyState
    time_summary: RaceTimeSummary

    @property
    def stop_count(self) -> int:
        return len(self.pit_stops)

    @property
    def compound_sequence(self) -> tuple[TireCompound, ...]:
        return tuple(stint.compound for stint in self.stints)

    @property
    def pit_laps(self) -> tuple[int, ...]:
        return tuple(stop.pit_lap for stop in self.pit_stops)


@dataclass(frozen=True)
class FullRacePlanComparison:
    """Ranked legal plans plus any starting choices without a legal finish."""

    best_plan: FullRacePlan
    plans: tuple[FullRacePlan, ...]
    illegal_starting_options: tuple[StartingTireOption, ...]


def _build_stints(laps: tuple[PlannedLap, ...]) -> tuple[PlannedStint, ...]:
    stints: list[PlannedStint] = []
    start = 0
    while start < len(laps):
        end = start
        while (
            end + 1 < len(laps)
            and laps[end + 1].tire_set_id == laps[start].tire_set_id
        ):
            end += 1
        stint_laps = laps[start : end + 1]
        stints.append(
            PlannedStint(
                tire_set_id=stint_laps[0].tire_set_id,
                compound=stint_laps[0].compound,
                start_lap=stint_laps[0].lap,
                end_lap=stint_laps[-1].lap,
                laps_completed=len(stint_laps),
                initial_tire_age=stint_laps[0].tire_age_at_start,
                final_tire_age=stint_laps[-1].tire_age_at_start + 1,
                total_time=sum(lap.total_time for lap in stint_laps),
                degradation_loss=sum(
                    lap.time_breakdown.degradation_loss for lap in stint_laps
                ),
                warmup_loss=sum(
                    lap.time_breakdown.warmup_loss for lap in stint_laps
                ),
            )
        )
        start = end + 1
    return tuple(stints)


def _build_time_summary(laps: tuple[PlannedLap, ...]) -> RaceTimeSummary:
    return RaceTimeSummary(
        track_base_time=sum(lap.time_breakdown.track_base_time for lap in laps),
        fuel_penalty=sum(lap.time_breakdown.fuel_penalty for lap in laps),
        compound_pace_offset=sum(
            lap.time_breakdown.compound_pace_offset for lap in laps
        ),
        car_pace_offset=sum(
            lap.time_breakdown.car_pace_offset for lap in laps
        ),
        driver_mode_adjustment=sum(
            lap.time_breakdown.driver_mode_adjustment for lap in laps
        ),
        degradation_loss=sum(
            lap.time_breakdown.degradation_loss for lap in laps
        ),
        warmup_loss=sum(lap.time_breakdown.warmup_loss for lap in laps),
        pit_loss=sum(lap.pit_loss for lap in laps),
    )


def recover_plan(
    optimizer: FullRaceOptimizer, option: StartingTireOption
) -> FullRacePlan:
    """Follow one cached Bellman policy forward and validate its exact cost."""
    if not option.is_legal:
        raise ValueError("cannot recover an illegal starting-tire strategy")

    config = optimizer.config
    state = option.initial_state
    planned_laps: list[PlannedLap] = []
    pit_stops: list[PlannedPitStop] = []
    cumulative_time = 0.0

    while not is_terminal(config, state):
        result = optimizer.solver.solve_state(state)
        if result.best_action is None or not math.isfinite(result.remaining_time):
            raise RuntimeError("finite policy recovery reached no legal action")

        outcome = transition(
            config,
            state,
            result.best_action,
            optimizer.car_performance,
        )
        cumulative_time += outcome.immediate_time
        planned_laps.append(
            PlannedLap(
                lap=state.lap,
                tire_set_id=state.current_tire.set_id,
                compound=state.current_tire.compound,
                tire_age_at_start=state.current_tire_age,
                effective_wear_units_at_start=state.effective_wear_units,
                warmup_step=state.warmup_step,
                action=result.best_action,
                time_breakdown=outcome.lap_time,
                pit_loss=outcome.pit_loss,
                cumulative_time=cumulative_time,
            )
        )
        if isinstance(result.best_action, Pit):
            pit_stops.append(
                PlannedPitStop(
                    pit_lap=state.lap,
                    from_tire_set_id=state.current_tire.set_id,
                    from_compound=state.current_tire.compound,
                    to_tire_set_id=outcome.next_state.current_tire.set_id,
                    to_compound=outcome.next_state.current_tire.compound,
                    pit_loss=outcome.pit_loss,
                    new_tire_starts_on_lap=outcome.next_state.lap,
                )
            )
        state = outcome.next_state

    if terminal_future_cost(config, state) != 0.0:
        raise RuntimeError("recovered policy does not finish legally")
    if len(planned_laps) != config.race_laps:
        raise RuntimeError("recovered policy has the wrong number of racing laps")

    laps = tuple(planned_laps)
    summary = _build_time_summary(laps)
    if not math.isclose(
        cumulative_time, option.total_time, rel_tol=1e-12, abs_tol=1e-9
    ) or not math.isclose(
        summary.total_time, option.total_time, rel_tol=1e-12, abs_tol=1e-9
    ):
        raise RuntimeError("reconstructed plan does not match its Bellman value")
    if len(pit_stops) != state.stops_completed:
        raise RuntimeError("reconstructed pit count does not match final state")

    return FullRacePlan(
        starting_tire_set_id=option.starting_action.set_id,
        starting_compound=option.initial_state.current_tire.compound,
        car_performance=optimizer.car_performance,
        predicted_total_time=option.total_time,
        laps=laps,
        stints=_build_stints(laps),
        pit_stops=tuple(pit_stops),
        compounds_used=state.compounds_used,
        final_state=state,
        time_summary=summary,
    )


def recover_all_plans(
    optimizer: FullRaceOptimizer,
    optimization: StartingTireOptimization | None = None,
) -> FullRacePlanComparison:
    """Recover and rank each legal starting tire's conditional optimum."""
    if optimization is None:
        optimization = optimizer.optimize_starting_tire()

    legal_plans = [
        recover_plan(optimizer, option)
        for option in optimization.options
        if option.is_legal
    ]
    option_order = {
        option.starting_action.set_id: index
        for index, option in enumerate(optimization.options)
    }
    legal_plans.sort(
        key=lambda plan: (
            plan.predicted_total_time,
            option_order[plan.starting_tire_set_id],
        )
    )
    if not legal_plans:
        raise ValueError("no legal full-race plan can be recovered")

    illegal = tuple(option for option in optimization.options if not option.is_legal)
    return FullRacePlanComparison(legal_plans[0], tuple(legal_plans), illegal)


def _action_label(action: RaceAction) -> str:
    if isinstance(action, StayOut):
        return "Stay Out"
    return f"Pit {action.set_id}"


def format_plan_comparison(
    comparison: FullRacePlanComparison,
    include_lap_by_lap: bool = True,
) -> str:
    """Return a deterministic human-readable summary of all recovered plans."""
    lines = ["FULL-RACE STARTING STRATEGY COMPARISON", ""]
    best_time = comparison.best_plan.predicted_total_time
    for rank, plan in enumerate(comparison.plans, start=1):
        delta = plan.predicted_total_time - best_time
        suffix = "Best" if rank == 1 else f"+{delta:.3f} s"
        sequence = " -> ".join(
            compound.value for compound in plan.compound_sequence
        )
        lines.append(
            f"{rank}. Start {plan.starting_compound.value} "
            f"({plan.starting_tire_set_id}): {plan.predicted_total_time:.3f} s "
            f"[{suffix}]"
        )
        lines.append(f"   Strategy: {sequence}")
        lines.append(
            "   Pit laps: "
            + (", ".join(str(lap) for lap in plan.pit_laps) or "None")
        )

    lines.extend(["", "BEST PLAN", ""])
    best = comparison.best_plan
    for number, stint in enumerate(best.stints, start=1):
        lines.append(
            f"Stint {number}: {stint.compound.value} {stint.tire_set_id}, "
            f"laps {stint.start_lap}-{stint.end_lap} "
            f"({stint.laps_completed} laps)"
        )
    lines.append("")
    for stop in best.pit_stops:
        lines.append(
            f"Pit lap {stop.pit_lap}: {stop.from_compound.value} "
            f"{stop.from_tire_set_id} -> {stop.to_compound.value} "
            f"{stop.to_tire_set_id}; new tire starts lap "
            f"{stop.new_tire_starts_on_lap}"
        )
    lines.extend(
        [
            "",
            "Time breakdown",
            f"  Track base:       {best.time_summary.track_base_time:.3f} s",
            f"  Fuel penalty:     {best.time_summary.fuel_penalty:.3f} s",
            f"  Compound offset:  {best.time_summary.compound_pace_offset:.3f} s",
            f"  Car pace offset:  {best.time_summary.car_pace_offset:.3f} s",
            f"  Driver mode:      {best.time_summary.driver_mode_adjustment:.3f} s",
            f"  Degradation:      {best.time_summary.degradation_loss:.3f} s",
            f"  Warm-up:          {best.time_summary.warmup_loss:.3f} s",
            f"  Pit loss:         {best.time_summary.pit_loss:.3f} s",
            f"  Total:            {best.predicted_total_time:.3f} s",
        ]
    )
    if include_lap_by_lap:
        lines.extend(["", "Lap-by-lap policy"])
        for lap in best.laps:
            lines.append(
                f"  Lap {lap.lap}: {lap.compound.value} {lap.tire_set_id}, "
                f"age {lap.tire_age_at_start}, wear "
                f"{lap.effective_wear_units_at_start / 100:.2f}, "
                f"{_action_label(lap.action)} [{lap.action.mode.value}], "
                f"{lap.total_time:.3f} s"
            )
    return "\n".join(lines)
