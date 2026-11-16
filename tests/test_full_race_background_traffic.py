"""Background traffic forecasts, execution, privacy, and strategic valuation."""

import unittest
from dataclasses import replace

from full_race.background_traffic import TrafficForecast
from full_race.controllers import SequentialGameTheoryController, MultiCarRaceRunner
from full_race.environment import FullRaceEnvironment
from full_race.models import (
    BackgroundTrafficParameters, Pit, StayOut, SelectStartingTire,
    RaceControlEvent, RaceControlState, TrackInteractionParameters,
    create_initial_state,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.transitions import transition
from tests.test_full_race_solver import tied_three_lap_config


def config(probability=.3, **changes):
    return replace(tied_three_lap_config(),
                   background_traffic=BackgroundTrafficParameters(True, probability, .8, 42),
                   **changes)


def environment(cfg=None):
    entries = (CarEntry('first', 'First Car'),
               CarEntry('second', 'Second Car', initial_time_offset=4),
               CarEntry('third', 'Third Car', initial_time_offset=4.5))
    env = MultiCarRaceEnvironment(cfg or config(), entries)
    env.reset({entry.car_id: SelectStartingTire('H1') for entry in entries})
    return env


def actions(first=None):
    return {'first': first or StayOut(), 'second': StayOut(), 'third': StayOut()}


class BackgroundTrafficTests(unittest.TestCase):
    def test_configuration_validation(self):
        for values in ({'probability': -.1}, {'probability': 1.1},
                       {'probability': float('nan')}, {'delay_seconds': -1},
                       {'delay_seconds': float('inf')}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                BackgroundTrafficParameters(**values)
        for values in ({'seed': True}, {'seed': .5}, {'enabled': 'yes'}):
            with self.subTest(values=values), self.assertRaises(TypeError):
                BackgroundTrafficParameters(**values)

    def test_equal_public_forecasts_without_private_draws(self):
        env = environment()
        obs = env.observe()
        self.assertEqual(obs.shared.pit_traffic_forecast, TrafficForecast(.3, .8))
        for view in obs.team_views:
            self.assertEqual(view.own.public.pit_traffic_forecast, obs.shared.pit_traffic_forecast)
            self.assertFalse(hasattr(view.own, 'draw'))
        env.step(actions(Pit('M1')))
        own = env.observe().for_car('first').own
        rival = env.observe().for_car('second').competitors[0]
        self.assertEqual(own.pending_traffic_forecast, TrafficForecast(.3, .8))
        self.assertEqual(rival.pending_traffic_forecast, own.pending_traffic_forecast)
        self.assertFalse(hasattr(rival, 'encountered'))

    def test_zero_and_certain_events_apply_on_outlap_once(self):
        for probability, expected in ((0, 0), (1, .8)):
            env = environment(config(probability))
            pit = env.step(actions(Pit('M1'))).for_car('first').record
            self.assertEqual(pit.time_breakdown.background_traffic_loss, 0)
            self.assertEqual(pit.total_time, 105)
            self.assertEqual(pit.sampled_traffic.encountered, bool(probability))
            outlap = env.step(actions()).for_car('first').record
            self.assertAlmostEqual(outlap.total_time, 100 + expected)
            self.assertEqual(outlap.resolved_traffic, pit.sampled_traffic)
            self.assertEqual(env.observe().for_car('first').own.last_background_traffic_loss, expected)
            self.assertEqual(outlap.wear_increment_units, 100)
            final = env.step(actions()).for_car('first').record
            self.assertEqual(final.time_breakdown.background_traffic_loss, 0)
            self.assertIsNone(final.resolved_traffic)

    def test_rejoin_dirty_air_and_background_delay_are_additive(self):
        env = environment(config(1, track_interactions=TrackInteractionParameters.balanced()))
        pit = env.step(actions(Pit('M1')))
        self.assertEqual(pit.ending_classification.for_car('first').position, 3)
        gap = pit.ending_classification.for_car('first').gap_to_car_ahead
        self.assertAlmostEqual(gap, .275)
        record = env.step(actions()).for_car('first').record
        self.assertEqual(record.following_effect.car_ahead_id, 'third')
        self.assertAlmostEqual(record.following_effect.time_loss, .25875)
        self.assertAlmostEqual(record.following_effect.close_range_time_gain, .1125)
        self.assertAlmostEqual(record.total_time, 100.94625)
        self.assertAlmostEqual(record.time_breakdown.total_time + record.pit_loss, record.total_time)

    def test_cancellation_on_controlled_outlap_and_no_controlled_pit_event(self):
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            env = environment(config(1, race_control_events=(RaceControlEvent(2, state, 1),)))
            env.step(actions(Pit('M1')))
            outlap = env.step(actions()).for_car('first').record
            self.assertIsNotNone(outlap.resolved_traffic)
            self.assertEqual(outlap.time_breakdown.background_traffic_loss, 0)
            self.assertEqual(env.step(actions()).for_car('first').record.time_breakdown.background_traffic_loss, 0)
            controlled = environment(config(1, race_control_events=(RaceControlEvent(1, state, 1),)))
            self.assertEqual(controlled.observe().shared.pit_traffic_forecast.probability, 0)
            self.assertIsNone(controlled.step(actions(Pit('M1'))).for_car('first').record.sampled_traffic)

    def test_last_legal_stop_final_outlap_and_final_lap_forecast(self):
        env = environment(config(1))
        env.step(actions())
        env.step(actions(Pit('M1')))
        self.assertEqual(env.observe().shared.pit_traffic_forecast, TrafficForecast())
        final = env.step(actions()).for_car('first').record
        self.assertAlmostEqual(final.total_time, 100.8)
        with self.assertRaises(RuntimeError):
            env.step(actions())

    def test_seed_reset_replay_observation_and_rejected_actions_do_not_consume_rng(self):
        envs = [environment(), environment()]
        before = envs[0].state
        for _ in range(3):
            envs[0].observe()
            with self.assertRaises(ValueError):
                envs[0].step({'first': Pit('M1'), 'second': StayOut(), 'third': Pit('H1')})
        self.assertEqual(before, envs[0].state)
        for env in envs:
            for action in (Pit('M1'), StayOut(), StayOut()):
                env.step(actions(action))
        self.assertEqual(envs[0].history, envs[1].history)
        history = envs[0].history
        envs[0].reset({entry.car_id: SelectStartingTire('H1') for entry in envs[0].entries})
        for action in (Pit('M1'), StayOut(), StayOut()):
            envs[0].step(actions(action))
        self.assertEqual(envs[0].history, history)

    def test_simultaneous_pits_use_stable_identity_order_and_distinct_draws(self):
        env = environment(config(.5))
        reverse = MultiCarRaceEnvironment(env.config, tuple(reversed(env.entries)))
        reverse.reset({entry.car_id: SelectStartingTire('H1') for entry in env.entries})
        joint = {entry.car_id: Pit('M1') for entry in env.entries}
        results = [item.step(joint) for item in (env, reverse)]
        draws = [results[0].for_car(entry.car_id).record.sampled_traffic.draw for entry in env.entries]
        self.assertEqual(len(set(draws)), 3)
        for entry in env.entries:
            self.assertEqual(results[0].for_car(entry.car_id).record.sampled_traffic,
                             results[1].for_car(entry.car_id).record.sampled_traffic)

    def test_disabled_equivalence_and_single_car_support(self):
        disabled = replace(config(), background_traffic=BackgroundTrafficParameters())
        multi = environment(disabled)
        single = FullRaceEnvironment(disabled)
        single.reset(SelectStartingTire('H1'))
        for action in (Pit('M1'), StayOut(), StayOut()):
            self.assertEqual(multi.step(actions(action)).for_car('first').record,
                             single.step(action).completed_lap)
        active = FullRaceEnvironment(config(1))
        active.reset(SelectStartingTire('H1'))
        active.step(Pit('M1'))
        self.assertAlmostEqual(active.step(StayOut()).completed_lap.total_time, 100.8)


class TrafficPayoffTests(unittest.TestCase):
    def setup_leaf(self, cfg=None, elapsed=None):
        cfg = cfg or config()
        plan = recover_all_plans(FullRaceOptimizer(cfg)).plans[0]
        controller = SequentialGameTheoryController('first', cfg, plan)
        order = ('first', 'second', 'third')
        states = {car: create_initial_state(cfg, SelectStartingTire('H1')) for car in order}
        elapsed = elapsed or {'first': 0, 'second': 4, 'third': 4.5}
        return controller, order, states, elapsed

    def test_expected_time_and_position_weight_branches_separately(self):
        controller, order, states, elapsed = self.setup_leaf(elapsed={'first': 0, 'second': .4, 'third': 2})
        joint = {car: Pit('M1') for car in order}
        outcome = controller._leaf(order, states, elapsed, joint)
        self.assertEqual(len(outcome.traffic_branches), 8)
        self.assertAlmostEqual(sum(b.probability for b in outcome.traffic_branches), 1)
        # Chance that First Car loses to Second Car: .3 * .7 = .21.
        self.assertAlmostEqual(outcome.position_for('first'), 1.21)
        baseline = transition(controller.config, states['first'], Pit('M1'))
        clean = baseline.immediate_time + controller._solver.solve_state(baseline.next_state).remaining_time
        self.assertAlmostEqual(outcome.time_for('first'), clean + .24)
        self.assertEqual(outcome.predicted_order[0], 'first')

    def test_branch_prediction_matches_certain_event_execution(self):
        cfg = config(1, track_interactions=TrackInteractionParameters.balanced())
        controller, order, states, elapsed = self.setup_leaf(cfg)
        outcome = controller._leaf(order, states, elapsed, actions(Pit('M1')))
        projection = next(p for p in outcome.traffic_branches[0].projections if p.car_id == 'first')
        self.assertEqual(projection.rejoin_position, 3)
        self.assertEqual(projection.car_ahead_id, 'third')
        self.assertAlmostEqual(projection.gap, .275)
        self.assertAlmostEqual(projection.dirty_air_loss, .25875)
        self.assertAlmostEqual(projection.close_range_gain, .1125)
        self.assertEqual(projection.background_delay, .8)
        env = environment(cfg)
        env.step(actions(Pit('M1')))
        actual = env.step(actions()).for_car('first').record
        self.assertAlmostEqual(actual.time_breakdown.background_traffic_loss, projection.background_delay)
        self.assertAlmostEqual(actual.following_effect.time_loss, projection.dirty_air_loss)

    def test_non_pit_branch_has_no_new_background_cost(self):
        controller, order, states, elapsed = self.setup_leaf()
        outcome = controller._leaf(order, states, elapsed, actions())
        self.assertEqual(len(outcome.traffic_branches), 1)
        self.assertTrue(all(p.background_delay == 0 for p in outcome.traffic_branches[0].projections))

    def test_discussed_example_point_24_background_plus_point_15_dirty_air(self):
        cfg = config(track_interactions=TrackInteractionParameters.balanced())
        controller, order, states, elapsed = self.setup_leaf(
            cfg, {'first': 0, 'second': 3.275, 'third': 3.775},
        )
        outcome = controller._leaf(order, states, elapsed, actions(Pit('M1')))
        for branch in outcome.traffic_branches:
            projection = next(p for p in branch.projections if p.car_id == 'first')
            self.assertAlmostEqual(projection.gap, 1)
            self.assertAlmostEqual(projection.dirty_air_loss, .15)
            self.assertEqual(projection.close_range_gain, 0)
        self.assertAlmostEqual(outcome.time_for('first'), 305.39)

    def test_final_lap_has_no_future_traffic_adjustment(self):
        controller, order, states, elapsed = self.setup_leaf(
            config(track_interactions=TrackInteractionParameters.balanced()),
        )
        for car in order:
            state = transition(controller.config, states[car], Pit('M1')).next_state
            states[car] = transition(controller.config, state, StayOut()).next_state
        result = controller._leaf(order, states, elapsed, actions())
        self.assertEqual(len(result.traffic_branches), 1)
        self.assertTrue(all(p.dirty_air_loss == p.close_range_gain == p.background_delay == 0
                            for p in result.traffic_branches[0].projections))

    def test_clean_rejoin_and_warmup_are_counted_once(self):
        base = config(1)
        cfg = replace(base, compound_models=tuple(
            replace(model, warmup_profile=(1.2,)) for model in base.compound_models
        ))
        controller, order, states, elapsed = self.setup_leaf(
            cfg, {'first': 0, 'second': 10, 'third': 20},
        )
        result = controller._leaf(order, states, elapsed, actions(Pit('M1')))
        projection = result.traffic_branches[0].projections[0]
        self.assertIsNone(projection.car_ahead_id)
        self.assertEqual(projection.dirty_air_loss, 0)
        # 300 clean race seconds + 5 pit + 1.2 warmup + .8 traffic.
        self.assertAlmostEqual(result.time_for('first'), 307)

    def test_existing_pending_event_is_not_recharged_after_outlap(self):
        controller, order, states, elapsed = self.setup_leaf()
        states = {car: transition(controller.config, state, Pit('M1')).next_state for car, state in states.items()}
        controller._evaluation_pending = {'first': TrafficForecast(.3, .8)}
        outcome = controller._leaf(order, states, elapsed, actions())
        self.assertEqual(len(outcome.traffic_branches), 2)
        self.assertTrue(all(p.background_delay == 0 for branch in outcome.traffic_branches for p in branch.projections))
        base = transition(controller.config, states['first'], StayOut())
        clean = elapsed['first'] + base.immediate_time + controller._solver.solve_state(base.next_state).remaining_time
        self.assertAlmostEqual(outcome.time_for('first'), clean + .24)

    def test_full_runner_integration_and_replay(self):
        cfg = config(.3, track_interactions=TrackInteractionParameters.balanced(), pit_reaction_time_seconds=0)
        results = []
        for _ in range(2):
            env = environment(cfg)
            plans = recover_all_plans(FullRaceOptimizer(cfg)).plans
            controllers = tuple(SequentialGameTheoryController(entry.car_id, cfg, plan)
                                for entry, plan in zip(env.entries, plans))
            result = MultiCarRaceRunner(env, controllers).run_to_finish()
            self.assertTrue(all(item.legal_finish for _, item in result.environment_result.cars))
            self.assertTrue(controllers[0].decision_history[0].evaluations[0].outcome.traffic_branches)
            results.append(result)
        self.assertEqual(results[0], results[1])
