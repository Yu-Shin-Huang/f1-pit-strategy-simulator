"""Pure payoff branches, information boundaries, and independent team decisions."""

import math
import unittest
from dataclasses import replace
from unittest.mock import patch

from full_race.controllers import MultiCarRaceRunner, PlanDeviationError, SequentialPitObservation
from full_race.game_evaluation import JointActionEvaluator
from full_race.game_team import GameTheoryTeamController
from full_race.models import (
    BackgroundTrafficParameters, CarPerformanceParameters, DriverPaceMode,
    PassingMode, PassingParameters, Pit, RaceControlEvent, RaceControlState,
    RaceControlStatus, SelectStartingTire, StayOut, TrackInteractionParameters,
    create_initial_state, standard_pace_mode_models,
)
from full_race.background_traffic import TrafficForecast
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.transitions import transition
from full_race.terminal import terminal_future_cost
from tests.test_full_race_solver import tied_three_lap_config
from tests.test_full_race_controller_runner import ScriptedController


ORDER = ('first', 'second', 'third')


def short_config(laps=1, **changes):
    base = tied_three_lap_config()
    return replace(base, race_laps=laps,
                   rules=replace(base.rules, minimum_distinct_dry_compounds=1), **changes)


def entries(offsets=(0, .25, 30), performances=None):
    performances = performances or {car: CarPerformanceParameters() for car in ORDER}
    return tuple(CarEntry(car, car.title() + ' Car', performances[car], offset) for car, offset in zip(ORDER, offsets))


def evaluator_inputs(config, offsets=(0, .25, 30), performances=None):
    entrants = entries(offsets, performances)
    states = {car: create_initial_state(config, SelectStartingTire('H1')) for car in ORDER}
    elapsed = {entry.car_id: entry.initial_time_offset for entry in entrants}
    evaluator = JointActionEvaluator(config, {entry.car_id: entry.performance for entry in entrants})
    return entrants, states, elapsed, evaluator


def hard_plan(config):
    return next(plan for plan in recover_all_plans(FullRaceOptimizer(config)).plans if plan.starting_tire_set_id == 'H1')


class JointEvaluatorTests(unittest.TestCase):
    def test_passing_weights_and_positions_match_independent_forced_environment_branches(self):
        config = short_config(track_interactions=TrackInteractionParameters.balanced(),
                              passing=PassingParameters(PassingMode.STOCHASTIC, seed=4))
        performances = {car: CarPerformanceParameters(-.2 if car == 'second' else 0) for car in ORDER}
        entrants, states, elapsed, evaluator = evaluator_inputs(config, performances=performances)
        actions = {car: StayOut() for car in ORDER}
        with patch('random.Random.random', side_effect=AssertionError('pure evaluation used RNG')):
            payoff = evaluator.evaluate(ORDER, states, elapsed, actions)
        self.assertEqual(len(payoff.branches), 2)
        self.assertAlmostEqual(math.fsum(branch.probability for branch in payoff.branches), 1)
        probability = payoff.branches[0].passing[0].assessment.probability
        self.assertAlmostEqual(dict(payoff.expected_positions)['first'], 1 + probability)
        self.assertAlmostEqual(dict(payoff.expected_positions)['second'], 2 - probability)
        for branch in payoff.branches:
            selected = branch.passing[0].branch.value
            forced = replace(config, passing=replace(config.passing, mode=PassingMode.DETERMINISTIC,
                                                      score_threshold=-100 if selected == 'PASS' else 100))
            env = MultiCarRaceEnvironment(forced, entrants)
            env.reset({car: SelectStartingTire('H1') for car in ORDER})
            actual = env.step(actions)
            self.assertEqual(branch.ending_order, tuple(car.car_id for car in actual.ending_classification.ordered_cars))
            for car in ORDER:
                self.assertAlmostEqual(dict(branch.ending_times)[car], actual.for_car(car).record.cumulative_time)
                self.assertEqual(dict(branch.next_states)[car], actual.for_car(car).record.resulting_state)
                self.assertAlmostEqual(dict(branch.projected_times)[car], actual.for_car(car).record.cumulative_time)

    def test_background_expected_position_is_not_rank_of_expected_time(self):
        config = short_config(laps=2, background_traffic=BackgroundTrafficParameters(True, .3, .8, 8))
        _, states, elapsed, evaluator = evaluator_inputs(config, offsets=(0, .4, 2))
        payoff = evaluator.evaluate(ORDER, states, elapsed, {car: Pit('M1') for car in ORDER})
        self.assertEqual(len(payoff.branches), 8)
        self.assertAlmostEqual(dict(payoff.expected_times)['first'], 205.24)
        self.assertAlmostEqual(dict(payoff.expected_positions)['first'], 1.21)
        self.assertLess(dict(payoff.expected_times)['first'], dict(payoff.expected_times)['second'])

    def test_overlapping_battle_probability_is_not_counted_twice(self):
        config = short_config(track_interactions=TrackInteractionParameters.balanced(), passing=PassingParameters(PassingMode.STOCHASTIC))
        _, states, elapsed, evaluator = evaluator_inputs(config, offsets=(0, .25, .4))
        payoff = evaluator.evaluate(ORDER, states, elapsed, {car: StayOut() for car in ORDER})
        self.assertEqual(len(payoff.branches), 2)
        self.assertTrue(all(sum(item.applied_to_classification for item in branch.passing) == 1 for branch in payoff.branches))
        self.assertTrue(all(branch.passing[1].draw is None for branch in payoff.branches))

    def test_pending_traffic_is_only_charged_to_current_lap(self):
        config = short_config(background_traffic=BackgroundTrafficParameters(True, .3, .8, 8))
        _, states, elapsed, evaluator = evaluator_inputs(config, offsets=(0, .4, 2))
        payoff = evaluator.evaluate(ORDER, states, elapsed, {car: StayOut() for car in ORDER},
                                    pending={'first': TrafficForecast(.3, .8)})
        self.assertAlmostEqual(dict(payoff.expected_times)['first'], 100.24)
        self.assertAlmostEqual(dict(payoff.expected_positions)['first'], 1.3)
        self.assertTrue(all(all(delay == 0 for _, delay in branch.future_delays) for branch in payoff.branches))

    def test_vsc_and_safety_car_terminal_predictions_match_environment(self):
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            config = short_config(race_control_events=(RaceControlEvent(1, state, 1),))
            entrants, states, elapsed, evaluator = evaluator_inputs(config, offsets=(0, 4, 12))
            env = MultiCarRaceEnvironment(config, entrants)
            observation = env.reset({car: SelectStartingTire('H1') for car in ORDER})
            actions = {car: StayOut() for car in ORDER}
            payoff = evaluator.evaluate(ORDER, states, elapsed, actions, observation.shared.race_control)
            lap = env.step(actions)
            self.assertEqual(len(payoff.branches), 1)
            for car in ORDER:
                self.assertAlmostEqual(dict(payoff.expected_times)[car], lap.for_car(car).record.cumulative_time)

    def test_private_future_schedule_cannot_change_green_forecast(self):
        configs = (short_config(laps=3), short_config(laps=3, race_control_events=(RaceControlEvent(2, RaceControlState.SAFETY_CAR, 1),)))
        payoffs = []
        for config in configs:
            _, states, elapsed, evaluator = evaluator_inputs(config)
            payoffs.append(evaluator.evaluate(ORDER, states, elapsed, {car: StayOut() for car in ORDER}))
        self.assertEqual(payoffs[0], payoffs[1])


class GameTeamTests(unittest.TestCase):
    def test_pit_stage_requires_a_private_pace_choice_for_the_same_lap(self):
        config = short_config(laps=2)
        env = MultiCarRaceEnvironment(config, entries())
        observation = env.reset({car: SelectStartingTire('H1') for car in ORDER})
        team = GameTheoryTeamController('first', config, hard_plan(config))
        with self.assertRaises(PlanDeviationError):
            team.choose_pit(SequentialPitObservation(observation.for_car('first'), ()))
        team.choose_pace(observation.for_car('first'))
        team.choose_pit(SequentialPitObservation(observation.for_car('first'), ()))
        env.step({car: StayOut() for car in ORDER})
        with self.assertRaises(PlanDeviationError):
            team.choose_pit(SequentialPitObservation(env.observe().for_car('first'), ()))

    def test_perfect_information_pit_table_matches_independent_small_game_enumeration(self):
        base = short_config(laps=3, pit_reaction_time_seconds=0)
        config = replace(base, compound_models=tuple(
            replace(model, pace_offset=-1 if model.compound.value == 'Soft' else 0)
            for model in base.compound_models))
        env = MultiCarRaceEnvironment(config, entries(offsets=(0, .4, .8)))
        observation = env.reset({car: SelectStartingTire('H1') for car in ORDER})
        team = GameTheoryTeamController('first', config, hard_plan(config))
        team.choose_pace(observation.for_car('first'))
        team.choose_pit(SequentialPitObservation(observation.for_car('first'), ()))
        states = {car: create_initial_state(config, SelectStartingTire('H1')) for car in ORDER}
        from full_race.models import legal_race_actions
        def remaining(state):
            if state.lap > config.race_laps:
                return terminal_future_cost(config, state)
            return min(transition(config, state, action).immediate_time + remaining(transition(config, state, action).next_state)
                       for action in legal_race_actions(config, state))
        def leaf(actions):
            times = {}
            for index, car in enumerate(ORDER):
                outcome = transition(config, states[car], actions[car])
                times[car] = index * .4 + outcome.immediate_time + remaining(outcome.next_state)
            ordered = sorted(ORDER, key=lambda car: (times[car], ORDER.index(car)))
            return {car: (ordered.index(car) + 1, times[car]) for car in ORDER}
        def resolve(index, actions):
            if index == len(ORDER):
                return leaf(actions)
            car = ORDER[index]
            options = [resolve(index + 1, {**actions, car: action}) for action in legal_race_actions(config, states[car])]
            return min(options, key=lambda option: option[car])
        for candidate in team.payoff_history[-1].evaluations:
            expected = resolve(1, {'first': candidate.action})
            for car in ORDER:
                self.assertAlmostEqual(candidate.outcome.position_for(car), expected[car][0])
                self.assertAlmostEqual(candidate.outcome.time_for(car), expected[car][1])

    def test_team_actively_selects_conserve_or_push_from_minimum_cost(self):
        for alpha, expected in ((0, DriverPaceMode.PUSH), (2, DriverPaceMode.CONSERVE)):
            base = short_config(laps=2)
            config = replace(base, compound_models=tuple(replace(model, alpha=alpha) for model in base.compound_models),
                             pace_mode_models=standard_pace_mode_models(), rules=replace(base.rules, maximum_stops=0))
            entrants = entries(offsets=(0, 10, 20))
            env = MultiCarRaceEnvironment(config, entrants)
            observation = env.reset({car: SelectStartingTire('H1') for car in ORDER})
            team = GameTheoryTeamController('first', config, hard_plan(config))
            pace = team.choose_pace(observation.for_car('first'))
            self.assertEqual(pace.mode, expected)
            analysis = team.payoff_history[-1]
            self.assertEqual(len(analysis.evaluations), 3)
            costs = [(candidate.outcome.position_for('first'), candidate.outcome.time_for('first'))
                     for candidate in analysis.evaluations]
            selected = next(candidate for candidate in analysis.evaluations if candidate.action == analysis.selected_action)
            self.assertEqual((selected.outcome.position_for('first'), selected.outcome.time_for('first')), min(costs))
            # Closed-form two-lap cost: immediate pace + first wear's degradation + final Push.
            expected_time = 199.6 if alpha == 0 else 201.65
            self.assertAlmostEqual(selected.outcome.time_for('first'), expected_time)

    def test_each_team_selects_minimum_payoff_and_environment_executes_only_submitted_actions(self):
        config = short_config(laps=3, pace_mode_models=standard_pace_mode_models(),
            track_interactions=TrackInteractionParameters.balanced(), passing=PassingParameters(PassingMode.STOCHASTIC, seed=4),
            background_traffic=BackgroundTrafficParameters(True, .3, .8, 9))
        entrants = entries(offsets=(0, .25, .4))
        teams = tuple(GameTheoryTeamController(car, config, hard_plan(config)) for car in ORDER)
        env = MultiCarRaceEnvironment(config, entrants)
        result = MultiCarRaceRunner(env, teams).run_to_finish()
        self.assertEqual(len({id(team) for team in teams}), 3)
        self.assertTrue(all(car.legal_finish for _, car in result.environment_result.cars))
        for team in teams:
            self.assertEqual(len(team.payoff_history), 6)
            for analysis in team.payoff_history:
                winner = min(analysis.evaluations, key=lambda candidate: team._cost(candidate.outcome, team.car_id))
                self.assertEqual(analysis.selected_action, winner.action)
                for candidate in analysis.evaluations:
                    self.assertAlmostEqual(sum(branch.probability for branch in candidate.outcome.joint_branches), 1)
                    for car in ORDER:
                        weighted_time = sum(branch.probability * dict(branch.projected_times)[car] for branch in candidate.outcome.joint_branches)
                        weighted_position = sum(branch.probability * (branch.projected_order.index(car) + 1)
                                                for branch in candidate.outcome.joint_branches)
                        self.assertAlmostEqual(candidate.outcome.time_for(car), weighted_time)
                        self.assertAlmostEqual(candidate.outcome.position_for(car), weighted_position)
                actual = env.history[analysis.lap - 1].for_car(team.car_id).record.action
                self.assertEqual(actual.mode, analysis.selected_action.mode)
                if analysis.stage == 'PIT':
                    self.assertEqual(actual, analysis.selected_action)

    def test_hidden_earlier_actual_pit_is_not_read_by_the_following_team(self):
        chosen = []
        for leader_pits in (False, True):
            config = short_config(laps=2, pit_reaction_time_seconds=1)
            entrants = entries(offsets=(0, .1, 4))
            env = MultiCarRaceEnvironment(config, entrants)
            team = GameTheoryTeamController('second', config, hard_plan(config))
            first = ScriptedController('first', (Pit('M1') if leader_pits else StayOut(), StayOut()), start_set='H1')
            third = ScriptedController('third', (StayOut(), StayOut()), start_set='H1')
            runner = MultiCarRaceRunner(env, (first, team, third))
            runner.start()
            runner.step()
            analysis = team.payoff_history[-1]
            self.assertEqual(analysis.visible_commitments, ())
            self.assertEqual(len(analysis.assumed_prior_actions), 1)
            chosen.append(analysis)
        self.assertEqual(chosen[0], chosen[1])

    def test_private_pace_and_own_wear_are_hidden_in_modeled_rival_responses(self):
        config = short_config(laps=2, pace_mode_models=standard_pace_mode_models(), pit_reaction_time_seconds=0)
        env = MultiCarRaceEnvironment(config, entries(offsets=(0, .25, .4)))
        observation = env.reset({car: SelectStartingTire('H1') for car in ORDER})
        team = GameTheoryTeamController('third', config, hard_plan(config))
        team.choose_pace(observation.for_car('third'))
        candidates = team.payoff_history[-1].evaluations
        for candidate in candidates:
            actions = dict(candidate.outcome.chosen_actions)
            self.assertTrue(all(actions[car].mode is DriverPaceMode.NORMAL for car in ('first', 'second')))
        # Earlier leaders cannot respond to the private candidate pace of Third Car.
        prefixes = [tuple(dict(candidate.outcome.chosen_actions)[car] for car in ('first', 'second')) for candidate in candidates]
        self.assertTrue(all(prefix == prefixes[0] for prefix in prefixes))
        self.assertIsNot(team._public_states, team._states)

    def test_seeded_team_race_replays_and_uses_public_control_state(self):
        from full_race.game_team_examples import run_game_teams
        first = run_game_teams(laps=5)
        second = run_game_teams(laps=5)
        self.assertEqual(first[3], second[3])
        self.assertTrue(all(car.legal_finish for _, car in first[3].environment_result.cars))
        self.assertTrue(all(len(team.payoff_history) == 10 for team in first[2]))
        self.assertEqual(first[1].history[3].car_results[0].record.race_control_state, RaceControlState.VSC)

    def test_modeled_opponent_state_does_not_receive_own_exact_wear(self):
        base = short_config(laps=3, pace_mode_models=standard_pace_mode_models(), pit_reaction_time_seconds=0)
        config = replace(base, compound_models=tuple(replace(model, alpha=.2) for model in base.compound_models))
        env = MultiCarRaceEnvironment(config, entries(offsets=(0, 2, 4)))
        env.reset({car: SelectStartingTire('H1') for car in ORDER})
        env.step({car: StayOut() for car in ORDER})
        observation = env.observe().for_car('third')
        responses = []
        for wear in (80, 130):
            team = GameTheoryTeamController('third', config, hard_plan(config))
            team.choose_pace(replace(observation, own=replace(observation.own, effective_wear_units=wear)))
            self.assertEqual(team._states['third'].effective_wear_units, wear)
            self.assertEqual(team._public_states['third'].effective_wear_units, 100)
            normal = next(candidate for candidate in team.payoff_history[-1].evaluations if candidate.action.mode is DriverPaceMode.NORMAL)
            responses.append(tuple(dict(normal.outcome.chosen_actions)[car] for car in ('first', 'second')))
        self.assertEqual(responses[0], responses[1])
