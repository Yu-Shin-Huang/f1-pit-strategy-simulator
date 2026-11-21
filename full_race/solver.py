"""Memoized Bellman solver for deterministic full-race continuation values."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    Pit,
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
from models import TireCompound


@dataclass(frozen=True)
class BellmanResult:
    """Best legal continuation from one state."""

    remaining_time: float
    best_action: RaceAction | None


def continuation_key(state):
    """Physical age is observed but does not affect future costs at fixed wear.

    Validate the original state first. Physics uses effective wear and explicit
    warmup_step; legal actions/terminal compound rules do not depend on age.
    Only values/actions are cached, never an age-dependent next-state object.
    """
    return (state.lap, state.current_tire, state.remaining_tires,
            state.compounds_used, state.stops_completed, state.warmup_step,
            state.effective_wear_units)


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
        from full_race.compact_solver import CompactGreenSolver
        self._compact = CompactGreenSolver(config, self.car_performance) if config.race_laps > 12 else None

    @property
    def cached_states(self) -> int:
        return len(self._compact.cache) if self._compact else len(self._cache)

    def clear_cache(self) -> None:
        self._cache.clear()
        if self._compact:
            self._compact.cache.clear()
            self._compact.hits = 0
        self.cache_hits = 0
        self.evaluated_states = 0

    def solve_state(self, state: StrategyState) -> BellmanResult:
        """Return the fastest legal continuation from ``state``."""
        validate_state_consistency(self.config, state)
        if self._compact:
            value, action = self._compact.solve_state(state)
            self.cache_hits = self._compact.hits
            self.evaluated_states = len(self._compact.cache)
            return BellmanResult(value, action)
        key = continuation_key(state)
        cached = self._cache.get(key)
        if cached is not None:
            self.cache_hits += 1
            return cached

        self.evaluated_states += 1
        if is_terminal(self.config, state):
            result = BellmanResult(
                remaining_time=terminal_future_cost(self.config, state),
                best_action=None,
            )
            self._cache[key] = result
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
        self._cache[key] = result
        return result


class CompoundFamilyStrategySolver:
    """Find the fastest exact timing within one compound sequence."""

    def __init__(
        self,
        config: FullRaceConfig,
        family: tuple[TireCompound, ...],
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        if not family:
            raise ValueError("compound family must not be empty")
        if len(family) - 1 > config.rules.maximum_stops:
            raise ValueError("compound family exceeds the maximum stop count")
        if len(set(family)) < config.rules.minimum_distinct_dry_compounds:
            raise ValueError("compound family cannot satisfy the compound rule")
        if any(first == second for first, second in zip(family, family[1:])):
            raise ValueError("compound family cannot repeat consecutive compounds")
        configured = {tire.compound for tire in config.available_inventory.sets}
        if any(compound not in configured for compound in family):
            raise ValueError("compound family requires an unavailable compound")

        self.config = config
        self.family = family
        self.car_performance = car_performance or CarPerformanceParameters()
        self._cache: dict[StrategyState, BellmanResult] = {}
        self.cache_hits = 0
        self.evaluated_states = 0

    def _validate_family_state(self, state: StrategyState) -> None:
        if state.stops_completed >= len(self.family):
            raise ValueError("state has progressed beyond the compound family")
        if state.current_tire.compound != self.family[state.stops_completed]:
            raise ValueError("state does not follow the configured compound family")

    def _family_actions(self, state: StrategyState) -> tuple[RaceAction, ...]:
        next_index = state.stops_completed + 1
        actions: list[RaceAction] = []
        for action in legal_race_actions(self.config, state):
            if not isinstance(action, Pit):
                actions.append(action)
            elif (
                next_index < len(self.family)
                and state.remaining_tires.get(action.set_id).compound
                == self.family[next_index]
            ):
                actions.append(action)
        return tuple(actions)

    def solve_state(self, state: StrategyState) -> BellmanResult:
        """Return the fastest continuation that completes this exact family."""
        validate_state_consistency(self.config, state)
        self._validate_family_state(state)
        cached = self._cache.get(state)
        if cached is not None:
            self.cache_hits += 1
            return cached

        self.evaluated_states += 1
        if is_terminal(self.config, state):
            completed_family = state.stops_completed == len(self.family) - 1
            legal_finish = terminal_future_cost(self.config, state) == 0.0
            result = BellmanResult(
                0.0 if completed_family and legal_finish else math.inf,
                None,
            )
            self._cache[state] = result
            return result

        best_time = math.inf
        best_action: RaceAction | None = None
        for action in self._family_actions(state):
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


class FixedPitScheduleStrategySolver:
    """Optimize driver modes while enforcing exact pit laps and tire sets."""

    def __init__(
        self,
        config: FullRaceConfig,
        pit_schedule: tuple[tuple[int, str], ...],
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        laps = tuple(lap for lap, _ in pit_schedule)
        set_ids = tuple(set_id for _, set_id in pit_schedule)
        if laps != tuple(sorted(laps)) or len(laps) != len(set(laps)):
            raise ValueError("pit-schedule laps must be unique and increasing")
        if any(lap < 1 or lap >= config.race_laps for lap in laps):
            raise ValueError("pit-schedule laps must occur before the final lap")
        if len(set_ids) != len(set(set_ids)):
            raise ValueError("a physical tire set cannot appear twice in a schedule")
        inventory_ids = {tire.set_id for tire in config.available_inventory.sets}
        if any(set_id not in inventory_ids for set_id in set_ids):
            raise ValueError("pit schedule requires an unavailable tire set")

        self.config = config
        self.pit_schedule = pit_schedule
        self.car_performance = car_performance or CarPerformanceParameters()
        self._required_pits = dict(pit_schedule)
        self._cache: dict[StrategyState, BellmanResult] = {}
        self.cache_hits = 0
        self.evaluated_states = 0
        from full_race.compact_solver import CompactGreenSolver
        self._compact = (CompactGreenSolver(config, self.car_performance, self._required_pits)
                         if config.race_laps > 12 else None)

    def _scheduled_actions(self, state: StrategyState) -> tuple[RaceAction, ...]:
        required_set = self._required_pits.get(state.lap)
        actions = legal_race_actions(self.config, state)
        if required_set is None:
            return tuple(action for action in actions if not isinstance(action, Pit))
        return tuple(
            action
            for action in actions
            if isinstance(action, Pit) and action.set_id == required_set
        )

    def solve_state(self, state: StrategyState) -> BellmanResult:
        """Return the fastest mode sequence for the configured pit schedule."""
        validate_state_consistency(self.config, state)
        if self._compact:
            value, action = self._compact.solve_state(state)
            self.cache_hits = self._compact.hits
            self.evaluated_states = len(self._compact.cache)
            return BellmanResult(value, action)
        key = continuation_key(state)
        cached = self._cache.get(key)
        if cached is not None:
            self.cache_hits += 1
            return cached

        self.evaluated_states += 1
        if is_terminal(self.config, state):
            used_all_stops = state.stops_completed == len(self.pit_schedule)
            legal_finish = terminal_future_cost(self.config, state) == 0.0
            result = BellmanResult(
                0.0 if used_all_stops and legal_finish else math.inf,
                None,
            )
            self._cache[key] = result
            return result

        best_time = math.inf
        best_action: RaceAction | None = None
        for action in self._scheduled_actions(state):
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
        self._cache[key] = result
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
