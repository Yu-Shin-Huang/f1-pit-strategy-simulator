"""Independent exhaustive validation for small deterministic races."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    RaceAction,
    StrategyState,
    legal_race_actions,
)
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.terminal import (
    is_terminal,
    terminal_future_cost,
    validate_state_consistency,
)
from full_race.transitions import transition


MAXIMUM_EXHAUSTIVE_RACE_LAPS = 6


@dataclass(frozen=True)
class ExhaustiveStrategy:
    """One legal complete action sequence found without dynamic programming."""

    actions: tuple[RaceAction, ...]
    total_time: float
    terminal_state: StrategyState


@dataclass(frozen=True)
class StartingTireValidation:
    """Bellman and exhaustive results for one fixed starting tire."""

    starting_tire_set_id: str
    legal_strategy_count: int
    bellman_time: float
    exhaustive_time: float
    bellman_actions: tuple[RaceAction, ...] | None
    exhaustive_actions: tuple[RaceAction, ...] | None
    matches: bool


@dataclass(frozen=True)
class ExhaustiveValidationReport:
    """Evidence that Bellman matches enumeration for every starting choice."""

    starting_tires: tuple[StartingTireValidation, ...]
    bellman_best_starting_tire_set_id: str
    exhaustive_best_starting_tire_set_id: str
    total_legal_strategies: int
    bellman_evaluated_states: int
    bellman_cache_hits: int

    @property
    def matches(self) -> bool:
        return (
            all(result.matches for result in self.starting_tires)
            and self.bellman_best_starting_tire_set_id
            == self.exhaustive_best_starting_tire_set_id
        )


def enumerate_legal_strategies(
    config: FullRaceConfig,
    initial_state: StrategyState,
    maximum_race_laps: int = MAXIMUM_EXHAUSTIVE_RACE_LAPS,
    car_performance: CarPerformanceParameters | None = None,
) -> tuple[ExhaustiveStrategy, ...]:
    """Enumerate every legal finishing path without caching or Bellman values."""
    if config.race_laps > maximum_race_laps:
        raise ValueError(
            f"exhaustive validation is limited to {maximum_race_laps} race laps"
        )
    validate_state_consistency(config, initial_state)

    strategies: list[ExhaustiveStrategy] = []

    def visit(
        state: StrategyState,
        actions: tuple[RaceAction, ...],
        elapsed_time: float,
    ) -> None:
        if is_terminal(config, state):
            if terminal_future_cost(config, state) == 0.0:
                strategies.append(
                    ExhaustiveStrategy(actions, elapsed_time, state)
                )
            return

        for action in legal_race_actions(config, state):
            outcome = transition(config, state, action, car_performance)
            visit(
                outcome.next_state,
                actions + (action,),
                elapsed_time + outcome.immediate_time,
            )

    visit(initial_state, (), 0.0)
    return tuple(strategies)


def _same_time(first: float, second: float) -> bool:
    if math.isinf(first) or math.isinf(second):
        return first == second
    return math.isclose(first, second, rel_tol=1e-12, abs_tol=1e-9)


def validate_bellman_against_exhaustive(
    config: FullRaceConfig,
    maximum_race_laps: int = MAXIMUM_EXHAUSTIVE_RACE_LAPS,
    car_performance: CarPerformanceParameters | None = None,
) -> ExhaustiveValidationReport:
    """Compare Bellman with every legal small-race strategy and raise on mismatch."""
    if config.race_laps > maximum_race_laps:
        raise ValueError(
            f"exhaustive validation is limited to {maximum_race_laps} race laps"
        )

    optimizer = FullRaceOptimizer(config, car_performance)
    optimization = optimizer.optimize_starting_tire()
    recovered = recover_all_plans(optimizer, optimization)
    recovered_by_start = {
        plan.starting_tire_set_id: plan for plan in recovered.plans
    }

    comparisons: list[StartingTireValidation] = []
    exhaustive_winner_id: str | None = None
    exhaustive_winner_time = math.inf
    total_legal_strategies = 0

    for option in optimization.options:
        strategies = enumerate_legal_strategies(
            config,
            option.initial_state,
            maximum_race_laps,
            optimizer.car_performance,
        )
        total_legal_strategies += len(strategies)
        exhaustive_best = (
            min(strategies, key=lambda strategy: strategy.total_time)
            if strategies
            else None
        )
        exhaustive_time = (
            exhaustive_best.total_time if exhaustive_best is not None else math.inf
        )
        exhaustive_actions = (
            exhaustive_best.actions if exhaustive_best is not None else None
        )
        recovered_plan = recovered_by_start.get(option.starting_action.set_id)
        bellman_actions = (
            tuple(lap.action for lap in recovered_plan.laps)
            if recovered_plan is not None
            else None
        )
        matches = _same_time(option.total_time, exhaustive_time) and (
            bellman_actions == exhaustive_actions
        )
        comparisons.append(
            StartingTireValidation(
                starting_tire_set_id=option.starting_action.set_id,
                legal_strategy_count=len(strategies),
                bellman_time=option.total_time,
                exhaustive_time=exhaustive_time,
                bellman_actions=bellman_actions,
                exhaustive_actions=exhaustive_actions,
                matches=matches,
            )
        )
        if exhaustive_time < exhaustive_winner_time:
            exhaustive_winner_time = exhaustive_time
            exhaustive_winner_id = option.starting_action.set_id

    if exhaustive_winner_id is None:
        raise AssertionError("exhaustive search found no legal starting strategy")

    report = ExhaustiveValidationReport(
        starting_tires=tuple(comparisons),
        bellman_best_starting_tire_set_id=(
            optimization.best_option.starting_action.set_id
        ),
        exhaustive_best_starting_tire_set_id=exhaustive_winner_id,
        total_legal_strategies=total_legal_strategies,
        bellman_evaluated_states=optimizer.solver.evaluated_states,
        bellman_cache_hits=optimizer.solver.cache_hits,
    )
    if not report.matches:
        raise AssertionError("Bellman result does not match exhaustive search")
    return report
