import unittest
from dataclasses import replace

from full_race.models import (
    MarkovRaceControlParameters,
    Pit,
    RaceControlEvent,
    RaceControlMode,
    RaceControlState,
    SafetyCarParameters,
    SelectStartingTire,
    StayOut,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.race_control import RaceControlDirector
from tests.test_full_race_solver import tied_three_lap_config


def entries_with_gaps(second=3.0, third=4.0):
    return (
        CarEntry("car_1", "First", initial_time_offset=0.0),
        CarEntry("car_2", "Second", initial_time_offset=second),
        CarEntry("car_3", "Third", initial_time_offset=third),
    )


def starts():
    return {
        "car_1": SelectStartingTire("H1"),
        "car_2": SelectStartingTire("H1"),
        "car_3": SelectStartingTire("H1"),
    }


class RaceControlDirectorTests(unittest.TestCase):
    def test_modes_and_probability_parameters_are_validated(self):
        with self.assertRaisesRegex(ValueError, "cannot also use scripted"):
            replace(
                tied_three_lap_config(),
                race_control_mode=RaceControlMode.MARKOV,
                race_control_events=(
                    RaceControlEvent(1, RaceControlState.VSC, 1),
                ),
            )
        with self.assertRaises(ValueError):
            MarkovRaceControlParameters(
                green_to_vsc=0.8,
                green_to_safety_car=0.3,
            )
        with self.assertRaises(ValueError):
            SafetyCarParameters(compression_remaining_fraction=1.1)

    def test_scripted_status_hides_duration_but_announces_ending_and_restart(self):
        config = replace(
            tied_three_lap_config(),
            race_control_events=(
                RaceControlEvent(1, RaceControlState.SAFETY_CAR, 2),
            ),
        )
        director = RaceControlDirector(config)

        first = director.reset()
        second = director.advance_after_lap()
        restart = director.advance_after_lap()

        self.assertEqual(first.state, RaceControlState.SAFETY_CAR)
        self.assertFalse(first.ending_this_lap)
        self.assertEqual(first.laps_elapsed, 0)
        self.assertTrue(second.ending_this_lap)
        self.assertEqual(second.laps_elapsed, 1)
        self.assertEqual(restart.state, RaceControlState.GREEN)
        self.assertTrue(restart.is_restart)
        self.assertFalse(hasattr(first, "expected_laps_remaining"))

    def test_markov_chain_announces_sampled_sc_end_before_current_lap(self):
        probabilities = MarkovRaceControlParameters(
            green_to_vsc=0.0,
            green_to_safety_car=1.0,
            vsc_continue_by_lap=(0.0,),
            vsc_to_safety_car=0.0,
            safety_car_continue_by_lap=(1.0, 0.0),
        )
        config = replace(
            tied_three_lap_config(),
            race_control_mode=RaceControlMode.MARKOV,
            markov_race_control=probabilities,
            race_control_seed=42,
        )
        director = RaceControlDirector(config)

        lap_one = director.reset()
        lap_two = director.advance_after_lap()
        lap_three = director.advance_after_lap()
        lap_four = director.advance_after_lap()

        self.assertEqual(lap_one.state, RaceControlState.GREEN)
        self.assertEqual(lap_two.state, RaceControlState.SAFETY_CAR)
        self.assertFalse(lap_two.ending_this_lap)
        self.assertEqual(lap_three.state, RaceControlState.SAFETY_CAR)
        self.assertTrue(lap_three.ending_this_lap)
        self.assertEqual(lap_four.state, RaceControlState.GREEN)
        self.assertTrue(lap_four.is_restart)

    def test_seeded_markov_sequences_are_reproducible(self):
        config = replace(
            tied_three_lap_config(),
            race_control_mode=RaceControlMode.MARKOV,
            race_control_seed=91,
        )

        def sequence():
            director = RaceControlDirector(config)
            statuses = [director.reset()]
            statuses.extend(director.advance_after_lap() for _ in range(20))
            return tuple(statuses)

        self.assertEqual(sequence(), sequence())


class SafetyCarEnvironmentTests(unittest.TestCase):
    def test_all_teams_see_markov_end_announcement_then_green_restart(self):
        probabilities = MarkovRaceControlParameters(
            green_to_vsc=0.0,
            green_to_safety_car=1.0,
            vsc_continue_by_lap=(0.0,),
            vsc_to_safety_car=0.0,
            safety_car_continue_by_lap=(1.0, 0.0),
        )
        config = replace(
            tied_three_lap_config(),
            race_control_mode=RaceControlMode.MARKOV,
            markov_race_control=probabilities,
        )
        entries = entries_with_gaps()
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(starts())

        lap_one = environment.step({entry.car_id: StayOut() for entry in entries})
        self.assertEqual(
            lap_one.observation.shared.race_control.state,
            RaceControlState.SAFETY_CAR,
        )
        self.assertFalse(lap_one.observation.shared.race_control.ending_this_lap)

        lap_two = environment.step(
            {entry.car_id: Pit("M1") for entry in entries}
        )
        self.assertTrue(lap_two.observation.shared.race_control.ending_this_lap)
        self.assertTrue(
            all(
                view.shared.race_control
                == lap_two.observation.shared.race_control
                for view in lap_two.observation.team_views
            )
        )

        lap_three = environment.step(
            {entry.car_id: StayOut() for entry in entries}
        )
        self.assertEqual(
            lap_three.observation.shared.race_control.state,
            RaceControlState.GREEN,
        )
        self.assertTrue(lap_three.observation.shared.race_control.is_restart)

    def test_safety_car_reduces_wear_and_progressively_compresses_gaps(self):
        config = replace(
            tied_three_lap_config(),
            race_control_events=(
                RaceControlEvent(1, RaceControlState.SAFETY_CAR, 3),
            ),
        )
        entries = entries_with_gaps(8.0, 14.0)
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(starts())

        first = environment.step({entry.car_id: StayOut() for entry in entries})

        self.assertEqual(
            tuple(round(car.gap_to_leader, 3) for car in first.ending_classification.ordered_cars),
            (0.0, 3.125, 5.55),
        )
        self.assertTrue(
            all(result.record.wear_increment_units == 25 for result in first.car_results)
        )
        self.assertTrue(
            all(result.record.race_control_state is RaceControlState.SAFETY_CAR for result in first.car_results)
        )

    def test_final_sc_lap_pit_reorders_then_forms_queue_before_restart(self):
        config = replace(
            tied_three_lap_config(),
            race_control_events=(
                RaceControlEvent(1, RaceControlState.SAFETY_CAR, 1),
            ),
        )
        entries = entries_with_gaps(3.0, 4.0)
        environment = MultiCarRaceEnvironment(config, entries)
        observation = environment.reset(starts())
        self.assertTrue(observation.shared.race_control.ending_this_lap)

        lap = environment.step(
            {
                "car_1": StayOut(),
                "car_2": Pit("M1"),
                "car_3": StayOut(),
            }
        )

        self.assertEqual(
            tuple(car.car_id for car in lap.ending_classification.ordered_cars),
            ("car_1", "car_3", "car_2"),
        )
        self.assertEqual(
            tuple(car.gap_to_leader for car in lap.ending_classification.ordered_cars),
            (0.0, 0.5, 1.0),
        )
        self.assertEqual(
            tuple(car.position_change for car in lap.ending_classification.ordered_cars),
            (0, 1, -1),
        )
        self.assertEqual(lap.for_car("car_2").record.pit_loss, 2.5)
        self.assertTrue(lap.observation.shared.race_control.is_restart)
        for result in lap.car_results:
            old_elapsed = entries_with_gaps(3.0, 4.0)[
                int(result.car_id[-1]) - 1
            ].initial_time_offset
            self.assertAlmostEqual(
                old_elapsed + result.record.total_time,
                result.record.cumulative_time,
            )


if __name__ == "__main__":
    unittest.main()
