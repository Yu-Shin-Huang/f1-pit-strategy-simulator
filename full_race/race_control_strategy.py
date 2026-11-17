"""Race-control-aware continuation values for adaptive and strategic layers."""

import math
from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    MarkovRaceControlParameters,
    RaceAction,
    RaceControlState,
    RaceControlStatus,
    StrategyState,
    legal_race_actions,
)
from full_race.solver import FullRaceStrategySolver
from full_race.terminal import is_terminal, terminal_future_cost, validate_state_consistency
from full_race.transitions import transition


@dataclass(frozen=True)
class RaceControlActionEvaluation:
    """Expected time after one legal action under the public control state."""

    action: RaceAction
    immediate_time: float
    expected_continuation_time: float

    @property
    def expected_total_time(self) -> float:
        return self.immediate_time + self.expected_continuation_time


@dataclass(frozen=True)
class RaceControlContinuationResult:
    """Minimum expected continuation and every current-action alternative."""

    expected_remaining_time: float
    best_action: RaceAction | None
    evaluations: tuple[RaceControlActionEvaluation, ...]


class RaceControlContinuationSolver:
    """Bellman decisions plus chance nodes for the active controlled period.

    Green continuation uses the existing deterministic Bellman solver. If a
    VSC or Safety Car is active, the solver follows its public ending signal
    and public transition beliefs until that period ends, choosing again after
    every future announcement. New incidents after a return to green are left
    to receding-horizon replanning when they actually occur.
    """

    def __init__(
        self,
        config: FullRaceConfig,
        car_performance: CarPerformanceParameters | None = None,
        beliefs: MarkovRaceControlParameters | None = None,
    ) -> None:
        self.config = config
        self.car_performance = car_performance or CarPerformanceParameters()
        self.beliefs = beliefs or config.markov_race_control
        self.green_solver = FullRaceStrategySolver(config, self.car_performance)
        self._cache: dict[
            tuple[StrategyState, RaceControlStatus],
            RaceControlContinuationResult,
        ] = {}
        self._chance_cache: dict[
            tuple[StrategyState, RaceControlState, int], float
        ] = {}

    def clear_cache(self) -> None:
        self._cache.clear()
        self._chance_cache.clear()
        self.green_solver.clear_cache()

    @staticmethod
    def _probability_for_age(values: tuple[float, ...], laps_elapsed: int) -> float:
        return values[min(laps_elapsed, len(values) - 1)]

    def _expected_observed_controlled_lap(
        self,
        state: StrategyState,
        control_state: RaceControlState,
        laps_elapsed: int,
    ) -> float:
        key = (state, control_state, laps_elapsed)
        cached = self._chance_cache.get(key)
        if cached is not None:
            return cached
        if is_terminal(self.config, state):
            value = terminal_future_cost(self.config, state)
        else:
            values = (
                self.beliefs.vsc_continue_by_lap
                if control_state is RaceControlState.VSC
                else self.beliefs.safety_car_continue_by_lap
            )
            continue_probability = self._probability_for_age(values, laps_elapsed)
            continuing = self.solve_state(
                state,
                RaceControlStatus(control_state, laps_elapsed, False),
            ).expected_remaining_time
            ending = self.solve_state(
                state,
                RaceControlStatus(control_state, laps_elapsed, True),
            ).expected_remaining_time
            value = continue_probability * continuing + (1 - continue_probability) * ending
        self._chance_cache[key] = value
        return value

    def remaining_after_lap(self, state: StrategyState, status: RaceControlStatus) -> float:
        """Public continuation value after a resolved lap, using public beliefs only."""
        return self._after_current_lap(state, status)

    def _after_current_lap(
        self,
        state: StrategyState,
        status: RaceControlStatus,
    ) -> float:
        if is_terminal(self.config, state):
            return terminal_future_cost(self.config, state)
        if status.state is RaceControlState.GREEN:
            return self.green_solver.solve_state(state).remaining_time
        if not status.ending_this_lap:
            return self._expected_observed_controlled_lap(
                state,
                status.state,
                status.laps_elapsed + 1,
            )
        if status.state is RaceControlState.SAFETY_CAR:
            return self.green_solver.solve_state(state).remaining_time

        # A VSC ending announcement hides whether the next lap is green or an
        # escalation to Safety Car. Condition the public beliefs on not staying
        # under VSC; scripted future events remain inaccessible.
        continue_probability = self._probability_for_age(
            self.beliefs.vsc_continue_by_lap,
            status.laps_elapsed,
        )
        ending_probability = max(0.0, 1 - continue_probability)
        escalation_probability = min(
            self.beliefs.vsc_to_safety_car,
            ending_probability,
        )
        conditional_escalation = (
            escalation_probability / ending_probability
            if ending_probability > 0
            else 0.0
        )
        green = self.green_solver.solve_state(state).remaining_time
        safety_car = self._expected_observed_controlled_lap(
            state,
            RaceControlState.SAFETY_CAR,
            0,
        )
        return (
            conditional_escalation * safety_car
            + (1 - conditional_escalation) * green
        )

    def solve_state(
        self,
        state: StrategyState,
        status: RaceControlStatus,
    ) -> RaceControlContinuationResult:
        validate_state_consistency(self.config, state)
        key = (state, status)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        if is_terminal(self.config, state):
            result = RaceControlContinuationResult(
                terminal_future_cost(self.config, state),
                None,
                (),
            )
            self._cache[key] = result
            return result

        evaluations = []
        for action in legal_race_actions(self.config, state):
            outcome = transition(
                self.config,
                state,
                action,
                self.car_performance,
                status,
            )
            continuation = self._after_current_lap(outcome.next_state, status)
            evaluations.append(
                RaceControlActionEvaluation(
                    action,
                    outcome.immediate_time,
                    continuation,
                )
            )
        best = min(evaluations, key=lambda item: item.expected_total_time)
        result = RaceControlContinuationResult(
            best.expected_total_time,
            best.action,
            tuple(evaluations),
        )
        if not math.isfinite(result.expected_remaining_time):
            # Infinity is valid only when no continuation can satisfy the tire
            # rules; retaining the deterministic first legal action keeps the
            # result auditable while the environment will eventually reject
            # the illegal finish.
            result = RaceControlContinuationResult(
                result.expected_remaining_time,
                evaluations[0].action,
                tuple(evaluations),
            )
        self._cache[key] = result
        return result
