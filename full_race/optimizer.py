"""Starting-tire optimization for the deterministic full-race planner."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    RaceAction,
    SelectStartingTire,
    StrategyState,
    create_initial_state,
    legal_starting_actions,
)
from full_race.solver import FullRaceStrategySolver
from models import TireCompound


@dataclass(frozen=True)
class StartingTireOption:
    """Bellman evaluation for one physical starting tire set."""

    starting_action: SelectStartingTire
    initial_state: StrategyState
    total_time: float
    first_race_action: RaceAction | None

    @property
    def is_legal(self) -> bool:
        return math.isfinite(self.total_time)


@dataclass(frozen=True)
class StartingTireOptimization:
    """Best starting set and the complete comparison used to select it."""

    best_option: StartingTireOption
    options: tuple[StartingTireOption, ...]


def validate_phase_one_inventory(config: FullRaceConfig) -> None:
    """Enforce one available new tire set for each dry compound in Phase 1."""
    available = config.available_inventory.sets
    if len(available) != len(TireCompound):
        raise ValueError(
            "Phase 1 requires exactly one available tire set per compound"
        )
    if {tire.compound for tire in available} != set(TireCompound):
        raise ValueError(
            "Phase 1 requires exactly one available tire set per compound"
        )
    if any(not tire.is_new for tire in available):
        raise ValueError("Phase 1 starting inventory requires new tire sets")


class FullRaceOptimizer:
    """Compare Bellman values for every legal Phase 1 starting tire."""

    def __init__(
        self,
        config: FullRaceConfig,
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        validate_phase_one_inventory(config)
        self.config = config
        self.car_performance = car_performance or CarPerformanceParameters()
        self.solver = FullRaceStrategySolver(config, self.car_performance)

    def optimize_starting_tire(self) -> StartingTireOptimization:
        """Return all starting-set evaluations and the fastest legal option."""
        options: list[StartingTireOption] = []
        best_option: StartingTireOption | None = None

        # Starting actions follow canonical tire-set order. Strict comparison
        # below preserves that deterministic order when total times are equal.
        for starting_action in legal_starting_actions(self.config):
            initial_state = create_initial_state(self.config, starting_action)
            result = self.solver.solve_state(initial_state)
            option = StartingTireOption(
                starting_action=starting_action,
                initial_state=initial_state,
                total_time=result.remaining_time,
                first_race_action=result.best_action,
            )
            options.append(option)
            if option.is_legal and (
                best_option is None or option.total_time < best_option.total_time
            ):
                best_option = option

        if best_option is None:
            raise ValueError(
                "no legal full-race strategy exists for the configured race"
            )
        return StartingTireOptimization(best_option, tuple(options))
