"""A separate fixed-plan controller with a game-based improvement gate."""
from dataclasses import replace
import math

from full_race.controllers import GameActionEvaluation
from full_race.game_team import GameTheoryTeamController
from full_race.models import Pit, StayOut, legal_race_actions
from full_race.race_control_strategy import RaceControlContinuationSolver
from full_race.solver import BellmanResult, continuation_key
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.transitions import transition
from full_race.starting_game import starting_plans


def format_adaptation_trace(history, title):
    pace = {row['lap']: row for row in history if row['stage'] == 'PACE'}
    lines = [f'# {title}', '',
             'Reference is rebuilt after a deviation. Follow-reference compares both '
             'executed pace and pit against the reference in force on that lap. '
             'PACE costs compare pace choices before pace commitment; PIT costs are '
             'conditional on the pace already chosen. Thus a pace deviation can have '
             'equal baseline/selected PIT costs. Costs are (expected position, total seconds).', '',
             '| Lap | Reference | Executed | Follow reference | Follow original fixed | PACE baseline → selected costs | PIT baseline → selected costs |',
             '|---|---|---|---|---|---|---|']
    for row in history:
        if row['stage'] != 'PIT':
            continue
        first = pace[row['lap']]
        lines.append(f"| {row['lap']} | `{row['reference_action']}` | `{row['selected_action']}` | "
                     f"{not row['deviated_from_reference']} | {row['follows_original_fixed']} | "
                     f"{first['baseline_cost']} → {first['selected_cost']} | "
                     f"{row['baseline_cost']} → {row['selected_cost']} |")
    return '\n'.join(lines)+'\n'


class ScheduledGreenContinuation:
    def __init__(self, config, performance, schedule):
        self.config, self.performance, self.schedule = config, performance, schedule
        self.cache = {}

    def clear_cache(self):
        self.cache.clear()

    def solve_state(self, state):
        key = continuation_key(state)
        if key in self.cache:
            return self.cache[key]
        if is_terminal(self.config, state):
            result = BellmanResult(terminal_future_cost(self.config, state), None)
        else:
            action = self.schedule.get(state.lap)
            if action not in legal_race_actions(self.config, state):
                result = BellmanResult(math.inf, None)
            else:
                outcome = transition(self.config, state, action, self.performance)
                result = BellmanResult(outcome.immediate_time + self.solve_state(outcome.next_state).remaining_time, action)
        self.cache[key] = result
        return result


class ScheduledControlContinuation(RaceControlContinuationSolver):
    def __init__(self, config, performance, schedule):
        super().__init__(config, performance)
        self.schedule = schedule
        self.green_solver = ScheduledGreenContinuation(config, performance, schedule)

    def candidate_actions(self, state):
        action = self.schedule[state.lap]
        if action not in legal_race_actions(self.config, state):
            raise ValueError('reference schedule is no longer legal')
        return (action,)


class BaselineAdaptiveController(GameTheoryTeamController):
    """Private fixed-plan fallback, game responses, and explicit deviation evidence.

    Candidate deviations use existing optimized continuation. The baseline uses
    its actual retained schedule under the same event beliefs and current joint
    physics. Rivals keep the existing public-information response model.
    """
    def __init__(self, *args, position_threshold=.05, time_threshold=.5, **kwargs):
        super().__init__(*args, **kwargs)
        if any(not math.isfinite(x) or x < 0 for x in (position_threshold, time_threshold)):
            raise ValueError('improvement thresholds must be finite and nonnegative')
        self.position_threshold, self.time_threshold = position_threshold, time_threshold
        self.adaptation_history = []
        self._schedule = {}
        self._prepared_lap = None
        self._needs_replan = False
        self._forced_action = None
        self._force_reference_continuation = False

    def choose_starting_tire(self, observation):
        # Deliberately start from fastest fixed, not the simultaneous starting game.
        self.plan = min(starting_plans(self.config, observation.car_performance), key=lambda p: p.predicted_total_time)
        from full_race.controllers import SequentialGameTheoryController
        decision = SequentialGameTheoryController.choose_starting_tire(self, observation)
        self._payoff_history.clear()
        self.adaptation_history.clear()
        self._schedule = {lap.lap: lap.action for lap in self.plan.laps}
        self._prepared_lap = None
        self._needs_replan = False
        self._pace_lap = None
        self._own_mode = self.opponent_pace_belief
        return replace(decision, reason=f'Baseline-adaptive: fastest fixed start {self.plan.starting_tire_set_id}')

    def _prepare(self, observation):
        super()._prepare(observation)
        lap = observation.shared.lap
        if self._prepared_lap != lap:
            if self._needs_replan:
                state = self._states[self.car_id]
                while not is_terminal(self.config, state):
                    action = self._solver.solve_state(state).best_action
                    self._schedule[state.lap] = action
                    state = transition(self.config, state, action, self.plan.car_performance).next_state
                self._needs_replan = False
            self._reference_action = self._schedule[lap]
            self._prepared_lap = lap
        self._reference_solver = ScheduledControlContinuation(self.config, self.plan.car_performance, dict(self._schedule))

    def _actions(self, car, public_world=False):
        actions = super()._actions(car, public_world)
        if car == self.car_id and not public_world and self._forced_action is not None:
            return (self._forced_action,)
        return actions

    def _joint_leaf(self, actions, public_world):
        # The full reference action retains its scheduled tail. Deviations use
        # optimized tails; an explicit baseline probe can force the fixed tail.
        own = actions[self.car_id]
        reference = self._reference_action
        if public_world or (own != reference and not self._force_reference_continuation):
            return super()._joint_leaf(actions, public_world)
        original = self._evaluator.solvers[self.car_id]
        self._evaluator.solvers[self.car_id] = self._reference_solver
        try:
            return super()._joint_leaf(actions, public_world)
        finally:
            self._evaluator.solvers[self.car_id] = original

    def _select(self, analysis, baseline, stage):
        baseline_cost = self._cost(baseline.outcome, self.car_id)
        eligible = []
        for evaluation in analysis.evaluations:
            cost = self._cost(evaluation.outcome, self.car_id)
            position_gain, time_gain = baseline_cost[0]-cost[0], baseline_cost[1]-cost[1]
            if (position_gain > self.position_threshold+1e-12 or
                    abs(position_gain) <= 1e-12 and time_gain > self.time_threshold+1e-9):
                eligible.append(evaluation)
        selected = min(eligible, key=lambda e: self._cost(e.outcome, self.car_id)) if eligible else baseline
        evaluations = analysis.evaluations
        if not any(e.action == baseline.action for e in evaluations):
            evaluations += (baseline,)
        self._payoff_history[-1] = replace(analysis, evaluations=evaluations, selected_action=selected.action)
        self.adaptation_history.append(dict(lap=analysis.lap, stage=stage,
            reference_action=repr(self._reference_action), baseline_action=repr(baseline.action),
            selected_action=repr(selected.action), baseline_cost=baseline_cost,
            selected_cost=self._cost(selected.outcome, self.car_id),
            follows_baseline=selected.action == baseline.action,
            position_threshold=self.position_threshold, time_threshold=self.time_threshold))
        return selected

    def choose_pace(self, observation):
        decision = super().choose_pace(observation)
        analysis = self.payoff_history[-1]
        self._own_mode = self._reference_action.mode
        self._forced_action = self._reference_action
        self._tree_cache = {}
        try:
            outcome = self._tree(0, {})
        finally:
            self._forced_action = None
            self._tree_cache = {}
        baseline = GameActionEvaluation(self._reference_action, outcome)
        selected = self._select(analysis, baseline, 'PACE')
        self._own_mode = selected.action.mode
        return replace(decision, mode=self._own_mode,
                       reason=f'Baseline improvement gate: {self.adaptation_history[-1]}')

    def choose_pit(self, observation):
        decision = super().choose_pit(observation)
        analysis = self.payoff_history[-1]
        reference = self._reference_action
        action = (Pit(reference.set_id, self._own_mode) if isinstance(reference, Pit)
                  else StayOut(self._own_mode))
        baseline = next(e for e in analysis.evaluations if e.action == action)
        if action != reference:
            # Pace is already committed: compare keeping the planned pit/tail
            # at that pace against candidate optimized continuations.
            self._force_reference_continuation = True
            self._leaf_cache = {}
            try:
                joint = dict(baseline.outcome.chosen_actions)
                baseline = GameActionEvaluation(action, self._joint_leaf(joint, False))
            finally:
                self._force_reference_continuation = False
                self._leaf_cache = {}
        selected = self._select(analysis, baseline, 'PIT')
        self._decision_history[-1] = replace(self._decision_history[-1], selected_action=selected.action)
        self._needs_replan = selected.action != reference
        self.adaptation_history[-1].update(deviated_from_reference=self._needs_replan,
            original_fixed_action=repr(self.plan.laps[analysis.lap-1].action),
            follows_original_fixed=selected.action == self.plan.laps[analysis.lap-1].action,
            visible_commitments=repr(observation.earlier_decisions),
            hidden_prior_actions=repr(analysis.assumed_prior_actions))
        return replace(decision, destination_set_id=(selected.action.set_id if isinstance(selected.action, Pit) else None),
                       reason=f'Baseline improvement gate: {self.adaptation_history[-1]}')
