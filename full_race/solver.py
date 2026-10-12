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


@dataclass(frozen=True)
class RankedContinuation:
    """One linked continuation retained by the K-best Bellman solver."""

    remaining_time: float
    first_action: RaceAction | None
    next_state: StrategyState | None
    child_rank: int | None


class KBestStrategySolver:
    """Retain the K fastest exact legal continuations from every state."""

    MAXIMUM_K = 50

    def __init__(
        self,
        config: FullRaceConfig,
        k: int = 5,
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        if (
            isinstance(k, bool)
            or not isinstance(k, int)
            or not 1 <= k <= self.MAXIMUM_K
        ):
            raise ValueError(f"k must be an integer from 1 to {self.MAXIMUM_K}")
        self.config = config
        self.k = k
        self.car_performance = car_performance or CarPerformanceParameters()
        self._cache: dict[StrategyState, tuple[RankedContinuation, ...]] = {}
        self.cache_hits = 0
        self.evaluated_states = 0
        self.candidate_combinations = 0

    @property
    def cached_states(self) -> int:
        return len(self._cache)

    def clear_cache(self) -> None:
        self._cache.clear()
        self.cache_hits = 0
        self.evaluated_states = 0
        self.candidate_combinations = 0

    def solve_state(
        self, state: StrategyState
    ) -> tuple[RankedContinuation, ...]:
        """Return up to K linked continuations in deterministic time order."""
        validate_state_consistency(self.config, state)
        if state in self._cache:
            self.cache_hits += 1
            return self._cache[state]

        self.evaluated_states += 1
        if is_terminal(self.config, state):
            terminal_cost = terminal_future_cost(self.config, state)
            continuations = (
                (RankedContinuation(0.0, None, None, None),)
                if terminal_cost == 0.0
                else ()
            )
            self._cache[state] = continuations
            return continuations

        candidates: list[RankedContinuation] = []
        for action in legal_race_actions(self.config, state):
            outcome = transition(
                self.config,
                state,
                action,
                self.car_performance,
            )
            children = self.solve_state(outcome.next_state)
            for child_rank, child in enumerate(children):
                self.candidate_combinations += 1
                candidates.append(
                    RankedContinuation(
                        remaining_time=(
                            outcome.immediate_time + child.remaining_time
                        ),
                        first_action=action,
                        next_state=outcome.next_state,
                        child_rank=child_rank,
                    )
                )

        # Python's sort is stable. Candidate generation follows the canonical
        # legal-action order and then child rank, providing deterministic ties.
        candidates.sort(key=lambda candidate: candidate.remaining_time)
        result = tuple(candidates[: self.k])
        self._cache[state] = result
        return result

    def recover_actions(
        self,
        initial_state: StrategyState,
        rank: int,
    ) -> tuple[RaceAction, ...]:
        """Follow linked candidate ranks to reconstruct one exact action path."""
        candidates = self.solve_state(initial_state)
        if not 0 <= rank < len(candidates):
            raise IndexError("continuation rank is unavailable")

        actions: list[RaceAction] = []
        state = initial_state
        current_rank = rank
        while not is_terminal(self.config, state):
            continuation = self.solve_state(state)[current_rank]
            if (
                continuation.first_action is None
                or continuation.next_state is None
                or continuation.child_rank is None
            ):
                raise RuntimeError("non-terminal K-best continuation is incomplete")
            actions.append(continuation.first_action)
            state = continuation.next_state
            current_rank = continuation.child_rank
        return tuple(actions)
