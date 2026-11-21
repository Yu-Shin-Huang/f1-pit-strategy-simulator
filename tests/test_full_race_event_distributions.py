from dataclasses import replace
import unittest
from full_race.models import MarkovRaceControlParameters, RaceControlState
from full_race.event_examples import timeline
from full_race.race_control_profiles import GENERIC_PROFILE, RaceControlProfile


class EventDistributionTests(unittest.TestCase):
    def test_forecast_includes_future_event_starts(self):
        from tests.test_full_race_solver import tied_three_lap_config
        from full_race.models import RaceControlMode, RaceControlStatus, SelectStartingTire, create_initial_state
        from full_race.race_control_strategy import RaceControlContinuationSolver
        base = tied_three_lap_config()
        state = create_initial_state(base, SelectStartingTire('H1'))
        quiet = replace(base, race_control_mode=RaceControlMode.MARKOV,
                        markov_race_control=MarkovRaceControlParameters.from_duration_distributions(
                            green_to_vsc=0, green_to_safety_car=0))
        active = replace(quiet, markov_race_control=MarkovRaceControlParameters.from_duration_distributions(
            green_to_vsc=1, green_to_safety_car=0, vsc_durations=(1,)))
        quiet_cost = RaceControlContinuationSolver(quiet).solve_state(state, RaceControlStatus()).expected_remaining_time
        active_cost = RaceControlContinuationSolver(active).solve_state(state, RaceControlStatus()).expected_remaining_time
        self.assertGreater(active_cost, quiet_cost)

    def test_pmf_conversion(self):
        parameters = MarkovRaceControlParameters.from_duration_distributions()
        for probabilities, expected in ((parameters.vsc_continue_by_lap, (.7, .3)),
                                         (parameters.safety_car_continue_by_lap, (.1, .4, .35, .15))):
            survival = 1
            for continuation, mass in zip(probabilities, expected):
                self.assertAlmostEqual(survival * (1-continuation), mass)
                survival *= continuation
            self.assertEqual(survival, 0)

    def test_invalid_distributions(self):
        for values in ((), (.5,), (-.1, 1.1), (float('nan'), 1)):
            with self.assertRaises(ValueError):
                MarkovRaceControlParameters.from_duration_distributions(vsc_durations=values)
        with self.assertRaises(ValueError):
            RaceControlProfile('bad', replace(GENERIC_PROFILE.parameters, vsc_to_safety_car=.01), 'test')

    def test_seeded_lifecycle(self):
        self.assertEqual(timeline(42), timeline(42))
        for seed in range(100):
            statuses = timeline(seed)
            for previous, current in zip(statuses, statuses[1:]):
                if previous.state is not RaceControlState.GREEN:
                    self.assertIn(current.state, (previous.state, RaceControlState.GREEN))
                    self.assertEqual(previous.ending_this_lap, current.state is RaceControlState.GREEN)
                    bound = 2 if previous.state is RaceControlState.VSC else 4
                    self.assertLess(previous.laps_elapsed, bound)
