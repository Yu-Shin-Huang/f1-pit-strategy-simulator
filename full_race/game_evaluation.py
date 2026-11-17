"""Pure joint-action forecasts reusing authoritative transitions and field physics."""

import math
from dataclasses import dataclass, replace

from full_race.background_traffic import TrafficForecast, traffic_forecast
from full_race.field_interactions import resolve_field_interactions
from full_race.field_timing import compressed_safety_car_times, time_order
from full_race.interactions import calculate_following_effect
from full_race.models import (
    CarPerformanceParameters, FullRaceConfig, PassingMode, Pit, RaceAction,
    RaceControlState, RaceControlStatus, StrategyState,
)
from full_race.passing import PassBranch, PassingOutcome
from full_race.race_control_strategy import RaceControlContinuationSolver
from full_race.transitions import transition


class _NeedChoice(Exception):
    def __init__(self, probability):
        self.probability = probability


class _BranchDirector:
    """No RNG: request a chance split when a reachable branch is unspecified."""
    def __init__(self, parameters, choices):
        self.parameters, self.choices, self.index = parameters, choices, 0

    def resolve(self, attacker, defender, assessment):
        branch = PassBranch.NOT_ELIGIBLE
        if assessment.eligible:
            if self.parameters.mode is PassingMode.STOCHASTIC:
                if self.index == len(self.choices):
                    raise _NeedChoice(assessment.probability)
                success = self.choices[self.index]
                self.index += 1
            else:
                success = assessment.score.total > self.parameters.score_threshold
            branch = PassBranch.PASS if success else PassBranch.NO_PASS
        return PassingOutcome(attacker, defender, assessment, self.parameters.mode,
                              self.parameters.seed, branch)  # Forecast, not a sampled event.


def passing_branches(config, order, elapsed, states, outcomes):
    """Enumerate reachable field branches with exact priority and no random draws."""
    if (config.passing.mode is PassingMode.DISABLED or not config.track_interactions.enabled):
        return ((1.0, outcomes, ()),)
    if not config.passing.resolve_three_car_interactions:
        raise ValueError('strategic passing evaluation requires the current field resolver')
    completed = []
    def visit(choices, weight):
        try:
            resolved, selected, _ = resolve_field_interactions(
                config, _BranchDirector(config.passing, choices), order, elapsed, states, outcomes)
        except _NeedChoice as chance:
            if chance.probability > 0:
                visit(choices + (True,), weight * chance.probability)
            if chance.probability < 1:
                visit(choices + (False,), weight * (1 - chance.probability))
        else:
            completed.append((weight, resolved, selected))
    visit((), 1.0)
    return tuple(completed)


def traffic_branches(forecasts):
    result = [(1.0, {})]
    for car, forecast in forecasts.items():
        result = [(weight * probability, {**delays, car: delay})
                  for weight, delays in result
                  for probability, delay in ((1 - forecast.probability, 0.0), (forecast.probability, forecast.delay_seconds))
                  if probability > 0]
    return result


@dataclass(frozen=True)
class JointForecastBranch:
    probability: float
    passing: tuple[PassingOutcome, ...]
    current_delays: tuple[tuple[str, float], ...]
    future_delays: tuple[tuple[str, float], ...]
    ending_times: tuple[tuple[str, float], ...]
    ending_order: tuple[str, ...]
    next_states: tuple[tuple[str, StrategyState], ...]
    projected_times: tuple[tuple[str, float], ...]
    projected_order: tuple[str, ...]
    next_traffic_adjustments: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class JointPayoff:
    expected_times: tuple[tuple[str, float], ...]
    expected_positions: tuple[tuple[str, float], ...]
    branches: tuple[JointForecastBranch, ...]


class JointActionEvaluator:
    """One authoritative lap, one next-lap traffic-time correction, then continuation.

    Race-control continuation uses the existing public-belief solver. No private
    schedules or environment RNG/state are accessed. Future traffic wear and
    future position battles are deliberately not rolled out.
    """
    def __init__(self, config: FullRaceConfig, performances: dict[str, CarPerformanceParameters]):
        self.config = config
        self.performances = dict(performances)
        self.solvers = {car: RaceControlContinuationSolver(config, performance)
                        for car, performance in performances.items()}

    def evaluate(self, order, states, elapsed, actions, status=RaceControlStatus(), pending=None):
        pending = pending or {}
        outcomes = {}
        for index, car in enumerate(order):
            ahead = order[index - 1] if index else None
            outcomes[car] = transition(
                self.config, states[car], actions[car], self.performances[car], status,
                car_ahead_id=ahead,
                starting_gap=max(0.0, elapsed[car] - elapsed[ahead]) if ahead else None,
            )
        current = {car: pending.get(car, TrafficForecast()) if status.state is RaceControlState.GREEN else TrafficForecast()
                   for car in order}
        forecast = traffic_forecast(self.config.background_traffic, status.state, states[order[0]].lap, self.config.race_laps)
        future = {car: forecast if isinstance(actions[car], Pit) else TrafficForecast() for car in order}
        branches = []
        for current_weight, delays in traffic_branches(current):
            delayed = {car: replace(result, lap_time=replace(result.lap_time, background_traffic_loss=delays[car]))
                       for car, result in outcomes.items()}
            passing = (passing_branches(self.config, order, elapsed, states, delayed)
                       if status.state is RaceControlState.GREEN else ((1.0, delayed, ()),))
            for pass_weight, resolved, selected in passing:
                ending = {car: elapsed[car] + resolved[car].immediate_time for car in order}
                ending_order = time_order(ending, order)
                if status.state is RaceControlState.SAFETY_CAR:
                    ending = compressed_safety_car_times(self.config, ending, ending_order, status.ending_this_lap)
                next_states = {car: resolved[car].next_state for car in order}
                continuation = {car: self.solvers[car].remaining_after_lap(next_states[car], status) for car in order}
                adjustments = {car: 0.0 for car in order}
                if states[order[0]].lap < self.config.race_laps and status.state is RaceControlState.GREEN:
                    for index, car in enumerate(ending_order):
                        ahead = ending_order[index - 1] if index else None
                        effect = calculate_following_effect(
                            self.config.track_interactions, RaceControlState.GREEN, 100, ahead,
                            max(0.0, ending[car] - ending[ahead]) if ahead else None)
                        adjustments[car] = effect.time_loss - effect.close_range_time_gain
                for future_weight, future_delays in traffic_branches(future):
                    times = {car: ending[car] + continuation[car] + adjustments[car] + future_delays[car] for car in order}
                    branches.append(JointForecastBranch(
                        current_weight * pass_weight * future_weight, selected,
                        tuple(delays.items()), tuple(future_delays.items()), tuple(ending.items()), ending_order,
                        tuple(next_states.items()), tuple(times.items()), time_order(times, ending_order),
                        tuple(adjustments.items()),
                    ))
        expected_times = tuple((car, math.fsum(branch.probability * dict(branch.projected_times)[car] for branch in branches))
                               for car in order)
        expected_positions = tuple((car, math.fsum(branch.probability * (branch.projected_order.index(car) + 1)
                                                   for branch in branches)) for car in order)
        return JointPayoff(expected_times, expected_positions, tuple(branches))
