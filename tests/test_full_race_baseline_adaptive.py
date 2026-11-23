from dataclasses import replace
import unittest

from full_race.baseline_adaptive import ScheduledGreenContinuation, ScheduledControlContinuation, format_adaptation_trace
from full_race.monte_carlo import default_experiment, run_batch
from full_race.starting_game import starting_plans
from full_race.models import create_initial_state, SelectStartingTire, RaceControlStatus
from full_race.evaluation_report import audit_race


class BaselineAdaptiveTests(unittest.TestCase):
    def test_retained_schedule_matches_nominal_plan(self):
        config = default_experiment((0,), 4).config
        plan = starting_plans(config, None)[0]
        schedule = {lap.lap: lap.action for lap in plan.laps}
        state = create_initial_state(config, SelectStartingTire(plan.starting_tire_set_id))
        solver = ScheduledGreenContinuation(config, plan.car_performance, schedule)
        self.assertAlmostEqual(solver.solve_state(state).remaining_time, plan.predicted_total_time)
        controlled = ScheduledControlContinuation(config, plan.car_performance, schedule)
        result = controlled.solve_state(state, RaceControlStatus())
        self.assertEqual(len(result.evaluations), 1)
        self.assertEqual(result.best_action, schedule[1])

    def test_logged_decisions_and_replay(self):
        experiment = replace(default_experiment((0, 1), 4), assignments=(('baseline','fixed','reactive'),))
        batch = run_batch(experiment)
        self.assertFalse(batch.failures)
        for race in batch.races:
            self.assertTrue(audit_race(race))
            self.assertTrue(race.replay_verified)
            history = dict(race.adaptation_histories)['1']
            self.assertEqual(len(history), 8)
            self.assertEqual([row['stage'] for row in history], ['PACE','PIT']*4)
            trace = format_adaptation_trace(history, 'Test race')
            self.assertIn('PACE baseline', trace)
            self.assertIn('PIT baseline', trace)
            self.assertIn('conditional on the pace already chosen', trace)

    def test_infinite_threshold_keeps_complete_fixed_schedule(self):
        from unittest.mock import patch
        from full_race.baseline_adaptive import BaselineAdaptiveController
        experiment = replace(default_experiment((0,), 4), assignments=(('baseline','fixed','fixed'),))
        class HoldPlan(BaselineAdaptiveController):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, position_threshold=10, time_threshold=1e9, **kwargs)
        with patch('full_race.baseline_adaptive.BaselineAdaptiveController', HoldPlan):
            held = run_batch(experiment)
        fixed = run_batch(replace(experiment, assignments=(('fixed','fixed','fixed'),)))
        self.assertFalse(held.failures)
        self.assertEqual(held.races[0].lap_history, fixed.races[0].lap_history)
        self.assertTrue(all(row['follows_baseline'] for row in dict(held.races[0].adaptation_histories)['1']))


if __name__ == '__main__':
    unittest.main()
