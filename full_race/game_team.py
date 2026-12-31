"""Independent game-theory teams: private pace best response, then pit commitment."""

import math
from dataclasses import dataclass, replace

from full_race.controllers import (
    GameActionEvaluation, GameDecisionAnalysis, PaceDecision, PitDecision,
    PlanDeviationError, PredictedGameOutcome, SequentialGameTheoryController, StrategyLabel,
    estimate_public_remaining_tires,
)
from full_race.game_evaluation import JointActionEvaluator
from full_race.transitions import transition
from full_race.models import (
    CarPerformanceParameters, DriverPaceMode, PassingMode, Pit, RaceAction, StayOut, StrategyState, TireInventory,
    WEAR_UNITS_PER_NORMAL_LAP, legal_race_actions,
)


@dataclass(frozen=True)
class TeamPayoffAnalysis:
    lap: int
    stage: str
    car_id: str
    opponent_pace_belief: DriverPaceMode
    state_estimates: tuple[tuple[str, StrategyState], ...]
    assumed_prior_actions: tuple
    visible_commitments: tuple
    evaluations: tuple[GameActionEvaluation, ...]
    selected_action: RaceAction


class GameTheoryTeamController(SequentialGameTheoryController):
    """Minimize (expected position, expected time) using only permitted observations.

    Rivals' pace is a declared fixed belief (Normal by default), not an asserted
    Nash equilibrium. Rival responses use public-only state estimates and never
    receive this team's actual private pace or exact wear. Hidden pit commitments
    use an independent legal continuation belief, not hidden actual actions.
    """
    def __init__(self, car_id, config, base_plan, opponent_pace_belief=DriverPaceMode.NORMAL):
        super().__init__(car_id, config, base_plan)
        if (config.passing.mode is not PassingMode.DISABLED and config.track_interactions.enabled
                and not config.passing.resolve_three_car_interactions):
            raise ValueError('game-theory teams require the current three-car passing resolver')
        if opponent_pace_belief not in {model.mode for model in config.pace_mode_models}:
            raise ValueError('opponent pace belief must be an enabled pace mode')
        self.opponent_pace_belief = opponent_pace_belief
        self._own_mode = opponent_pace_belief
        self._pace_lap = None
        self._payoff_history = []
        self._evaluator = None

    @property
    def payoff_history(self):
        return tuple(self._payoff_history)

    def choose_starting_tire(self, observation):
        from full_race.starting_game import solve_starting_game, starting_plans
        if observation.public_grid:
            self.starting_analysis = solve_starting_game(self.config, observation.public_grid)
            selected = self.starting_analysis.selected[self.starting_analysis.order.index(self.car_id)]
            self.plan = next(plan for plan in starting_plans(self.config, observation.car_performance)
                             if plan.starting_tire_set_id == selected)
        decision = super().choose_starting_tire(observation)
        self._payoff_history.clear()
        self._pace_lap = None
        self._own_mode = self.opponent_pace_belief
        return replace(decision, reason=(f'Simultaneous starting game: {self.starting_analysis.method}; '
                                        f'select {self.plan.starting_tire_set_id}')) if observation.public_grid else decision

    def _prepare(self, observation):
        self._remember_public_compounds(observation)
        self._observation = observation
        self._classification = replace(observation.shared.classification, ordered_cars=tuple(
            car for car in observation.shared.classification.ordered_cars if not car.retired))
        self._order = tuple(car.car_id for car in self._classification.ordered_cars)
        self._states = {car: state for car, state in self._estimated_states(observation).items()
                        if car in self._order}
        self._elapsed = {car.car_id: car.cumulative_elapsed_time for car in self._classification.ordered_cars}
        self._pending = {self.car_id: observation.own.pending_traffic_forecast,
                         **{rival.car_id: rival.pending_traffic_forecast for rival in observation.competitors}}
        if self._evaluator is None:
            performances = {car: self.plan.car_performance if car == self.car_id else CarPerformanceParameters()
                            for car in self._order}
            self._evaluator = JointActionEvaluator(self.config, performances)
            self._public_evaluator = JointActionEvaluator(self.config, {car: CarPerformanceParameters() for car in self._order})
        # A modeled rival sees public compound/stint/stops, not own private wear/inventory.
        public = observation.own.public
        available = self.config.available_inventory.sets
        current = next(tire for tire in available if tire.compound == public.current_compound)
        seen = frozenset(self._seen_compounds[self.car_id])
        self._public_states = dict(self._states)
        self._public_states[self.car_id] = StrategyState(
            lap=public.lap, current_tire=current,
            current_tire_age=current.initial_age + public.tire_stint_laps,
            remaining_tires=estimate_public_remaining_tires(available, current, seen, public.stops_completed),
            compounds_used=seen, stops_completed=public.stops_completed,
            warmup_step=self._warmup_step(public.current_compound, public.tire_stint_laps, public.stops_completed),
            effective_wear_units=(current.initial_age + public.tire_stint_laps) * WEAR_UNITS_PER_NORMAL_LAP,
        )
        self._leaf_cache, self._tree_cache = {}, {}

    def _mode(self, car, public_world):
        return self.opponent_pace_belief if public_world or car != self.car_id else self._own_mode

    def _actions(self, car, public_world=False):
        states = self._public_states if public_world else self._states
        evaluator = self._public_evaluator if public_world else self._evaluator
        state = states[car]
        mode = self._mode(car, public_world)
        candidates = []
        seen_pit_signatures = set()
        for action in legal_race_actions(self.config, state):
            if action.mode is not mode:
                continue
            if isinstance(action, Pit):
                tire = state.remaining_tires.get(action.set_id)
                sig = (tire.compound, tire.initial_age)
                if sig in seen_pit_signatures:
                    continue
                seen_pit_signatures.add(sig)
            # Avoid policies that knowingly leave no legal compound/inventory finish.
            following = transition(self.config, state, action, evaluator.performances[car]).next_state
            if math.isfinite(evaluator.solvers[car].green_solver.solve_state(following).remaining_time):
                candidates.append(action)
        if not candidates:
            raise PlanDeviationError(f'no legally finishable continuation for {car}')
        return tuple(candidates)

    def _independent_action(self, car, public_world):
        evaluator = self._public_evaluator if public_world else self._evaluator
        state = (self._public_states if public_world else self._states)[car]
        best = evaluator.solvers[car].green_solver.solve_state(state).best_action
        intended = Pit(best.set_id, self._mode(car, public_world)) if isinstance(best, Pit) else StayOut(self._mode(car, public_world))
        candidates = self._actions(car, public_world)
        return intended if intended in candidates else candidates[0]

    def _visible(self, car, earlier):
        return (self._classification.for_car(car).gap_to_leader - self._classification.for_car(earlier).gap_to_leader
                + self.environment_tolerance() >= self.config.pit_reaction_time_seconds)

    def _joint_leaf(self, actions, public_world):
        key = (public_world, tuple((car, actions[car]) for car in self._order))
        if key not in self._leaf_cache:
            evaluator = self._public_evaluator if public_world else self._evaluator
            states = self._public_states if public_world else self._states
            payoff = evaluator.evaluate(self._order, states, self._elapsed, actions,
                                        self._observation.shared.race_control, self._pending)
            base = PredictedGameOutcome.from_times_and_actions(payoff.expected_times, tuple(actions.items()))
            self._leaf_cache[key] = PredictedGameOutcome(
                base.predicted_times, base.predicted_order, base.chosen_actions,
                payoff.expected_positions, joint_branches=payoff.branches,
            )
        return self._leaf_cache[key]

    @staticmethod
    def _cost(outcome, car):
        # Stable numerical ties; no meaningful preference for summation noise.
        return round(outcome.position_for(car), 12), round(outcome.time_for(car), 9)

    def _tree(self, index, actions, public_world=False):
        key = (index, public_world, tuple((car, actions[car]) for car in self._order[:index]))
        if key in self._tree_cache:
            return self._tree_cache[key]
        if index == len(self._order):
            result = self._joint_leaf(actions, public_world)
        else:
            car = self._order[index]
            # A rival's decision is computed in a public belief world, concealing
            # this team's exact wear, performance, and privately selected pace.
            policy_world = public_world or car != self.car_id
            prefix = {}
            for earlier in self._order[:index]:
                if self._visible(car, earlier):
                    chosen = actions[earlier]
                    prefix[earlier] = (Pit(chosen.set_id, self._mode(earlier, policy_world)) if isinstance(chosen, Pit)
                                       else StayOut(self._mode(earlier, policy_world)))
                else:
                    prefix[earlier] = self._independent_action(earlier, policy_world)
            alternatives = [self._tree(index + 1, {**prefix, car: action}, policy_world)
                            for action in self._actions(car, policy_world)]
            best = min(alternatives, key=lambda outcome: self._cost(outcome, car))
            chosen = dict(best.chosen_actions)[car]
            actual = Pit(chosen.set_id, self._mode(car, public_world)) if isinstance(chosen, Pit) else StayOut(self._mode(car, public_world))
            if policy_world == public_world and prefix == actions:
                result = best
            else:
                result = self._tree(index + 1, {**actions, car: actual}, public_world)
        self._tree_cache[key] = result
        return result

    def choose_pace(self, observation):
        self._prepare(observation)
        evaluations = []
        modes = sorted((model.mode for model in self.config.pace_mode_models), key=lambda mode: mode is not DriverPaceMode.NORMAL)
        for mode in modes:
            self._own_mode = mode
            self._tree_cache = {}
            outcome = self._tree(0, {})
            evaluations.append(GameActionEvaluation(dict(outcome.chosen_actions)[self.car_id], outcome))
        selected = min(evaluations, key=lambda item: self._cost(item.outcome, self.car_id))
        self._own_mode, self._pace_lap = selected.action.mode, observation.shared.lap
        self._payoff_history.append(TeamPayoffAnalysis(
            observation.shared.lap, 'PACE', self.car_id, self.opponent_pace_belief,
            tuple(self._states.items()), (), (), tuple(evaluations), selected.action))
        return PaceDecision(self.car_id, self._own_mode,
            f'Minimum expected cost selects {self._own_mode.value}; rivals assumed {self.opponent_pace_belief.value}')

    def choose_pit(self, observation):
        race = observation.race
        if self._pace_lap != race.shared.lap:
            raise PlanDeviationError('team must choose its private pace before its pit commitment')
        self._prepare(race)
        index = self._order.index(self.car_id)
        visible = {item.car_id: item for item in observation.earlier_decisions}
        prefix, assumed = {}, []
        for car in self._order[:index]:
            if car in visible:
                commitment = visible[car]
                if commitment.pits:
                    state = self._states[car]
                    tire = next(tire for tire in state.remaining_tires.sets if tire.compound == commitment.destination_compound)
                    action = Pit(tire.set_id, self.opponent_pace_belief)
                else:
                    action = StayOut(self.opponent_pace_belief)
            else:
                action = self._independent_action(car, False)
                assumed.append((car, action))
            prefix[car] = action
        evaluations = tuple(GameActionEvaluation(action, self._tree(index + 1, {**prefix, self.car_id: action}))
                            for action in self._actions(self.car_id))
        selected = min(evaluations, key=lambda item: self._cost(item.outcome, self.car_id))
        self._decision_history.append(GameDecisionAnalysis(race.shared.lap, self.car_id, True,
            len(visible) == index, evaluations, selected.action))
        self._payoff_history.append(TeamPayoffAnalysis(
            race.shared.lap, 'PIT', self.car_id, self.opponent_pace_belief, tuple(self._states.items()),
            tuple(assumed), observation.earlier_decisions, evaluations, selected.action))
        cost = self._cost(selected.outcome, self.car_id)
        return PitDecision(self.car_id, selected.action.set_id if isinstance(selected.action, Pit) else None,
            f'Minimum expected cost ({cost[0]:.6f}, {cost[1]:.3f}s); private pace {self._own_mode.value}; '
            f'{len(assumed)} earlier commitments estimated', StrategyLabel.INDEPENDENT)


def format_team_payoffs(controller):
    lines = [f'TEAM {controller.car_id}: lower (expected position, expected total time) wins.']
    lines.append('PACE rows include forecast pit responses; only pace is committed at that stage.')
    for analysis in controller.payoff_history:
        own = dict(analysis.state_estimates)[controller.car_id]
        lines.append(f'Lap {analysis.lap} {analysis.stage}: own wear={own.effective_wear_units}; '
                     f'rival pace belief={analysis.opponent_pace_belief.value}; hidden earlier assumptions={len(analysis.assumed_prior_actions)}')
        for candidate in analysis.evaluations:
            mark = '*' if candidate.action == analysis.selected_action else ' '
            lines.append(f' {mark} {candidate.action!r}: E[position]={candidate.outcome.position_for(controller.car_id):.6f}, '
                         f'E[time]={candidate.outcome.time_for(controller.car_id):.3f}s; '
                         f'chance branches={len(candidate.outcome.joint_branches)}')
    return '\n'.join(lines)
