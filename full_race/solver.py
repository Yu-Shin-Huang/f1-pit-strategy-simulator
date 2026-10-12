"""Memoized Bellman solver for deterministic full-race continuation values."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    RaceAction,
    StrategyState,
    legal_race_actions,
)
from full_race.terminal import (
    is_terminal,
    terminal_future_cost,
    validate_state_consistency,
)
from full_race.transitions import transition


@dataclass(frozen=True)
class BellmanResult:
    """Best legal continuation from one state."""

    remaining_time: float
    best_action: RaceAction | None


class FullRaceStrategySolver:
    """Solve minimum remaining race time and retain the optimal policy."""

    def __init__(
        self,
        config: FullRaceConfig,
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        self.config = config
        self.car_performance = car_performance or CarPerformanceParameters()
        self._cache: dict[StrategyState, BellmanResult] = {}
        self.cache_hits = 0
        self.evaluated_states = 0

    @property
    def cached_states(self) -> int:
        return len(self._cache)

    def clear_cache(self) -> None:
        self._cache.clear()
        self.cache_hits = 0
        self.evaluated_states = 0

    def solve_state(self, state: StrategyState) -> BellmanResult:
        """Return the fastest legal continuation from ``state``."""
        validate_state_consistency(self.config, state)

        cached = self._cache.get(state)
        if cached is not None:
            self.cache_hits += 1
            return cached

        self.evaluated_states += 1
        if is_terminal(self.config, state):
            result = BellmanResult(
                remaining_time=terminal_future_cost(self.config, state),
                best_action=None,
            )
            self._cache[state] = result
            return result

        best_time = math.inf
        best_action: RaceAction | None = None

        # legal_race_actions is deterministic: Stay Out first, followed by
        # canonical tire-set order. Strict comparison preserves that tie-break.
        for action in legal_race_actions(self.config, state):
            outcome = transition(
                self.config,
                state,
                action,
                self.car_performance,
            )
            future = self.solve_state(outcome.next_state)
            candidate_time = outcome.immediate_time + future.remaining_time
            if candidate_time < best_time:
                best_time = candidate_time
                best_action = action

        result = BellmanResult(best_time, best_action)
        self._cache[state] = result
        return result
