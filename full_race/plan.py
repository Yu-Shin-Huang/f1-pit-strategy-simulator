"""Recover and format complete plans from the cached Bellman policy."""

import math
from dataclasses import dataclass
from itertools import permutations

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    Pit,
    RaceAction,
    SelectStartingTire,
    StayOut,
    StrategyState,
    create_initial_state,
    legal_starting_actions,
)
from full_race.optimizer import (
    FullRaceOptimizer,
    StartingTireOptimization,
    StartingTireOption,
    validate_phase_one_inventory,
)
from full_race.physics import LapTimeBreakdown
from full_race.solver import CompoundFamilyStrategySolver, KBestStrategySolver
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


@dataclass(frozen=True)
class StartingTirePlanRanking:
    """Up to K exact plans conditional on one physical starting set."""

    starting_tire_set_id: str
    plans: tuple[FullRacePlan, ...]


@dataclass(frozen=True)
class RankedFullRacePlan:
    """One globally ranked exact plan and its loss to the fastest plan."""

    rank: int
    plan: FullRacePlan
    time_delta_to_best: float


@dataclass(frozen=True)
class KBestPlanCollection:
    """Global and starting-tire-conditional K-best exact strategies."""

    requested_k: int
    global_plans: tuple[RankedFullRacePlan, ...]
    plans_by_starting_tire: tuple[StartingTirePlanRanking, ...]
    evaluated_states: int
    cache_hits: int
    candidate_combinations: int


@dataclass(frozen=True)
class RankedFamilyPlan:
    """The fastest exact plan from one distinct compound family."""

    rank: int
    family: tuple[TireCompound, ...]
    plan: FullRacePlan
    time_delta_to_best: float


@dataclass(frozen=True)
class FamilyPlanCollection:
    """Best plan from each family, ranked across distinct families."""

    requested_k: int
    plans: tuple[RankedFamilyPlan, ...]
    families_evaluated: int
    evaluated_states: int
    cache_hits: int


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


def build_plan_from_actions(
    config: FullRaceConfig,
    starting_action: SelectStartingTire,
    actions: tuple[RaceAction, ...],
    car_performance: CarPerformanceParameters | None = None,
    predicted_total_time: float | None = None,
) -> FullRacePlan:
    """Build and validate a complete plan from one exact action sequence."""
    if len(actions) != config.race_laps:
        raise ValueError("complete plan requires exactly one action per race lap")

    performance = car_performance or CarPerformanceParameters()
    state = create_initial_state(config, starting_action)
    starting_compound = state.current_tire.compound
    planned_laps: list[PlannedLap] = []
    pit_stops: list[PlannedPitStop] = []
    cumulative_time = 0.0

    for action in actions:
        if is_terminal(config, state):
            raise ValueError("action sequence continues after the race finish")
        outcome = transition(
            config,
            state,
            action,
            performance,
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
                action=action,
                time_breakdown=outcome.lap_time,
                pit_loss=outcome.pit_loss,
                cumulative_time=cumulative_time,
            )
        )
        if isinstance(action, Pit):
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
    expected_time = (
        cumulative_time if predicted_total_time is None else predicted_total_time
    )
    if not math.isclose(
        cumulative_time, expected_time, rel_tol=1e-12, abs_tol=1e-9
    ) or not math.isclose(
        summary.total_time, expected_time, rel_tol=1e-12, abs_tol=1e-9
    ):
        raise RuntimeError("reconstructed plan does not match its Bellman value")
    if len(pit_stops) != state.stops_completed:
        raise RuntimeError("reconstructed pit count does not match final state")

    return FullRacePlan(
        starting_tire_set_id=starting_action.set_id,
        starting_compound=starting_compound,
        car_performance=performance,
        predicted_total_time=expected_time,
        laps=laps,
        stints=_build_stints(laps),
        pit_stops=tuple(pit_stops),
        compounds_used=state.compounds_used,
        final_state=state,
        time_summary=summary,
    )


def recover_plan(
    optimizer: FullRaceOptimizer, option: StartingTireOption
) -> FullRacePlan:
    """Follow one cached Bellman policy and use the shared exact-plan builder."""
    if not option.is_legal:
        raise ValueError("cannot recover an illegal starting-tire strategy")

    state = option.initial_state
    actions: list[RaceAction] = []
    while not is_terminal(optimizer.config, state):
        result = optimizer.solver.solve_state(state)
        if result.best_action is None or not math.isfinite(result.remaining_time):
            raise RuntimeError("finite policy recovery reached no legal action")
        actions.append(result.best_action)
        state = transition(
            optimizer.config,
            state,
            result.best_action,
            optimizer.car_performance,
        ).next_state

    return build_plan_from_actions(
        optimizer.config,
        option.starting_action,
        tuple(actions),
        optimizer.car_performance,
        option.total_time,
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


def recover_k_best_plans(
    config: FullRaceConfig,
    k: int = 5,
    car_performance: CarPerformanceParameters | None = None,
) -> KBestPlanCollection:
    """Return true exact top-K plans globally and for every starting tire."""
    validate_phase_one_inventory(config)
    performance = car_performance or CarPerformanceParameters()
    solver = KBestStrategySolver(config, k, performance)
    conditional: list[StartingTirePlanRanking] = []
    all_plans: list[FullRacePlan] = []

    for starting_action in legal_starting_actions(config):
        initial_state = create_initial_state(config, starting_action)
        continuations = solver.solve_state(initial_state)
        plans: list[FullRacePlan] = []
        seen_actions: set[tuple[RaceAction, ...]] = set()
        for rank, continuation in enumerate(continuations):
            actions = solver.recover_actions(initial_state, rank)
            if actions in seen_actions:
                continue
            seen_actions.add(actions)
            plans.append(
                build_plan_from_actions(
                    config,
                    starting_action,
                    actions,
                    performance,
                    continuation.remaining_time,
                )
            )
        ranking = StartingTirePlanRanking(starting_action.set_id, tuple(plans))
        conditional.append(ranking)
        all_plans.extend(plans)

    # The input order is canonical starting-set order followed by conditional
    # rank. Stable sorting therefore provides a deterministic exact-time tie.
    all_plans.sort(key=lambda plan: plan.predicted_total_time)
    exact_seen: set[tuple[str, tuple[RaceAction, ...]]] = set()
    global_unique: list[FullRacePlan] = []
    for plan in all_plans:
        key = (
            plan.starting_tire_set_id,
            tuple(lap.action for lap in plan.laps),
        )
        if key in exact_seen:
            continue
        exact_seen.add(key)
        global_unique.append(plan)
        if len(global_unique) == k:
            break

    if not global_unique:
        raise ValueError("no legal full-race strategy exists for the configured race")
    best_time = global_unique[0].predicted_total_time
    ranked = tuple(
        RankedFullRacePlan(
            rank=index,
            plan=plan,
            time_delta_to_best=plan.predicted_total_time - best_time,
        )
        for index, plan in enumerate(global_unique, start=1)
    )
    return KBestPlanCollection(
        requested_k=k,
        global_plans=ranked,
        plans_by_starting_tire=tuple(conditional),
        evaluated_states=solver.evaluated_states,
        cache_hits=solver.cache_hits,
        candidate_combinations=solver.candidate_combinations,
    )


def enumerate_compound_families(
    config: FullRaceConfig,
) -> tuple[tuple[TireCompound, ...], ...]:
    """Enumerate legal no-repeat families for the Phase 1 tire inventory."""
    validate_phase_one_inventory(config)
    compounds = tuple(
        tire.compound for tire in config.available_inventory.sets
    )
    minimum_stints = config.rules.minimum_distinct_dry_compounds
    maximum_stints = min(
        len(compounds),
        config.rules.maximum_stops + 1,
    )
    return tuple(
        family
        for stint_count in range(minimum_stints, maximum_stints + 1)
        for family in permutations(compounds, stint_count)
    )


def recover_best_family_plans(
    config: FullRaceConfig,
    k: int = 5,
    car_performance: CarPerformanceParameters | None = None,
) -> FamilyPlanCollection:
    """Return only the fastest exact plan from each of the best K families."""
    if (
        isinstance(k, bool)
        or not isinstance(k, int)
        or not 1 <= k <= KBestStrategySolver.MAXIMUM_K
    ):
        raise ValueError(
            f"k must be an integer from 1 to {KBestStrategySolver.MAXIMUM_K}"
        )
    performance = car_performance or CarPerformanceParameters()
    families = enumerate_compound_families(config)
    starting_by_compound = {
        config.available_inventory.get(action.set_id).compound: action
        for action in legal_starting_actions(config)
    }
    plans: list[tuple[tuple[TireCompound, ...], FullRacePlan]] = []
    evaluated_states = 0
    cache_hits = 0

    for family in families:
        starting_action = starting_by_compound[family[0]]
        state = create_initial_state(config, starting_action)
        solver = CompoundFamilyStrategySolver(config, family, performance)
        initial_result = solver.solve_state(state)
        actions: list[RaceAction] = []
        while not is_terminal(config, state):
            result = solver.solve_state(state)
            if result.best_action is None or not math.isfinite(result.remaining_time):
                actions = []
                break
            actions.append(result.best_action)
            state = transition(
                config,
                state,
                result.best_action,
                performance,
            ).next_state
        evaluated_states += solver.evaluated_states
        cache_hits += solver.cache_hits
        if len(actions) != config.race_laps:
            continue
        plans.append(
            (
                family,
                build_plan_from_actions(
                    config,
                    starting_action,
                    tuple(actions),
                    performance,
                    initial_result.remaining_time,
                ),
            )
        )

    plans.sort(key=lambda item: item[1].predicted_total_time)
    selected = plans[:k]
    if not selected:
        raise ValueError("no legal compound-family strategy exists")
    best_time = selected[0][1].predicted_total_time
    ranked = tuple(
        RankedFamilyPlan(
            rank=index,
            family=family,
            plan=plan,
            time_delta_to_best=plan.predicted_total_time - best_time,
        )
        for index, (family, plan) in enumerate(selected, start=1)
    )
    return FamilyPlanCollection(
        requested_k=k,
        plans=ranked,
        families_evaluated=len(families),
        evaluated_states=evaluated_states,
        cache_hits=cache_hits,
    )


def _action_label(action: RaceAction) -> str:
    if isinstance(action, StayOut):
        return "Stay Out"
    return f"Pit {action.set_id}"


def _mode_summary(plan: FullRacePlan) -> str:
    counts: dict[str, int] = {}
    for lap in plan.laps:
        label = lap.action.mode.value
        counts[label] = counts.get(label, 0) + 1
    return ", ".join(f"{label} {count}" for label, count in counts.items())


def format_k_best_plans(collection: KBestPlanCollection) -> str:
    """Format the true exact ranking separately from compound families."""
    lines = [f"TOP {len(collection.global_plans)} EXACT STRATEGIES", ""]
    family_counts: dict[tuple[TireCompound, ...], int] = {}
    family_best: dict[tuple[TireCompound, ...], RankedFullRacePlan] = {}
    for ranked in collection.global_plans:
        plan = ranked.plan
        family = plan.compound_sequence
        family_counts[family] = family_counts.get(family, 0) + 1
        family_best.setdefault(family, ranked)
        sequence = " -> ".join(
            f"{stint.compound.value} {stint.tire_set_id}"
            for stint in plan.stints
        )
        pit_laps = ", ".join(str(lap) for lap in plan.pit_laps) or "None"
        lines.extend(
            [
                f"{ranked.rank}. {plan.predicted_total_time:.3f} s "
                f"[+{ranked.time_delta_to_best:.3f} s]",
                f"   {sequence}",
                f"   Pit laps: {pit_laps}",
                f"   Modes: {_mode_summary(plan)}",
            ]
        )

    lines.extend(["", "STRATEGY FAMILIES", ""])
    for family, best in family_best.items():
        sequence = " -> ".join(compound.value for compound in family)
        lines.append(sequence)
        lines.append(f"  Best exact rank: {best.rank}")
        lines.append(f"  Plans in top {len(collection.global_plans)}: {family_counts[family]}")

    lines.extend(
        [
            "",
            f"K-best states: {collection.evaluated_states}; "
            f"cache hits: {collection.cache_hits}; "
            f"candidate combinations: {collection.candidate_combinations}",
        ]
    )
    return "\n".join(lines)


def format_family_plans(collection: FamilyPlanCollection) -> str:
    """Format one optimal exact plan from each selected compound family."""
    lines = [f"TOP {len(collection.plans)} STRATEGY FAMILIES", ""]
    for ranked in collection.plans:
        plan = ranked.plan
        sequence = " -> ".join(
            f"{stint.compound.value} {stint.tire_set_id}"
            for stint in plan.stints
        )
        pit_laps = ", ".join(str(lap) for lap in plan.pit_laps) or "None"
        lines.extend(
            [
                f"{ranked.rank}. {sequence}",
                f"   Best time: {plan.predicted_total_time:.3f} s "
                f"[+{ranked.time_delta_to_best:.3f} s]",
                f"   Best pit laps: {pit_laps}",
                f"   Modes: {_mode_summary(plan)}",
            ]
        )
    lines.extend(
        [
            "",
            f"Families evaluated: {collection.families_evaluated}; "
            f"states: {collection.evaluated_states}; "
            f"cache hits: {collection.cache_hits}",
        ]
    )
    return "\n".join(lines)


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
