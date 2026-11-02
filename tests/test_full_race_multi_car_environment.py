import unittest
from dataclasses import replace

from full_race.environment import FullRaceEnvironment
from full_race.models import (
    CarPerformanceParameters,
    Pit,
    RaceControlEvent,
    RaceControlState,
    SelectStartingTire,
    StayOut,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from tests.test_full_race_solver import tied_three_lap_config


def three_entries() -> tuple[CarEntry, ...]:
    return (
        CarEntry("car_1", "First Car"),
        CarEntry("car_2", "Second Car"),
        CarEntry("car_3", "Third Car"),
    )


def starting_tires(set_id: str = "H1") -> dict[str, SelectStartingTire]:
    return {
        entry.car_id: SelectStartingTire(set_id) for entry in three_entries()
    }


class MultiCarConfigurationTests(unittest.TestCase):
    def test_phase_three_requires_exactly_three_unique_cars(self) -> None:
        config = tied_three_lap_config()
        with self.assertRaisesRegex(ValueError, "exactly three"):
            MultiCarRaceEnvironment(config, three_entries()[:2])
        duplicated = (
            CarEntry("same", "First"),
            CarEntry("same", "Second"),
            CarEntry("third", "Third"),
        )
        with self.assertRaisesRegex(ValueError, "unique"):
            MultiCarRaceEnvironment(config, duplicated)

    def test_car_entry_validates_identity_and_starting_offset(self) -> None:
        with self.assertRaises(ValueError):
            CarEntry("", "Car")
        with self.assertRaises(ValueError):
            CarEntry("car", "")
        with self.assertRaisesRegex(ValueError, "offset"):
            CarEntry("car", "Car", initial_time_offset=-0.1)


class MultiCarLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = tied_three_lap_config()
        self.environment = MultiCarRaceEnvironment(self.config, three_entries())

    def test_reset_creates_synchronized_independent_states(self) -> None:
        observation = self.environment.reset(starting_tires())

        self.assertEqual(observation.shared.lap, 1)
        self.assertEqual(len(observation.team_views), 3)
        self.assertTrue(all(car.strategy_state.lap == 1 for car in self.environment.state.cars))
        self.assertTrue(
            all(
                view.own.current_tire_set_id == "H1"
                and "M1" in {tire.set_id for tire in view.own.remaining_tire_sets}
                for view in observation.team_views
            )
        )

    def test_race_control_is_public_and_changes_at_start_of_lap(self) -> None:
        config = replace(
            self.config,
            race_control_events=(
                RaceControlEvent(2, RaceControlState.VSC, 1),
                RaceControlEvent(3, RaceControlState.SAFETY_CAR, 1),
            ),
        )
        environment = MultiCarRaceEnvironment(config, three_entries())
        observation = environment.reset(starting_tires())
        self.assertEqual(observation.shared.race_control.state, RaceControlState.GREEN)

        lap_one = environment.step(
            {entry.car_id: StayOut() for entry in three_entries()}
        )
        self.assertEqual(
            lap_one.observation.shared.race_control.state,
            RaceControlState.VSC,
        )
        self.assertTrue(
            all(
                view.shared.race_control == lap_one.observation.shared.race_control
                for view in lap_one.observation.team_views
            )
        )

        lap_two = environment.step(
            {entry.car_id: Pit("M1") for entry in three_entries()}
        )
        self.assertEqual(
            lap_two.observation.shared.race_control.state,
            RaceControlState.SAFETY_CAR,
        )
        # The completed second lap was under VSC, even though its resulting
        # observation announces the lap-three Safety Car state.
        self.assertTrue(
            all(result.record.pit_loss == 3.0 for result in lap_two.car_results)
        )

    def test_vsc_preserves_non_pitting_gaps_with_common_controlled_time(self) -> None:
        config = replace(
            self.config,
            race_control_events=(
                RaceControlEvent(1, RaceControlState.VSC, 1),
            ),
        )
        entries = (
            CarEntry("car_1", "First", initial_time_offset=0.0),
            CarEntry(
                "car_2",
                "Second",
                CarPerformanceParameters(clean_air_pace_offset=-1.0),
                initial_time_offset=2.0,
            ),
            CarEntry(
                "car_3",
                "Third",
                CarPerformanceParameters(clean_air_pace_offset=1.0),
                initial_time_offset=5.0,
            ),
        )
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(
            {
                "car_1": SelectStartingTire("S1"),
                "car_2": SelectStartingTire("M1"),
                "car_3": SelectStartingTire("H1"),
            }
        )

        lap = environment.step({entry.car_id: StayOut() for entry in entries})

        self.assertEqual(
            tuple(result.record.total_time for result in lap.car_results),
            (130.0, 130.0, 130.0),
        )
        self.assertEqual(
            tuple(
                car.gap_to_leader
                for car in lap.ending_classification.ordered_cars
            ),
            (0.0, 2.0, 5.0),
        )
        self.assertTrue(
            all(result.record.wear_increment_units == 50 for result in lap.car_results)
        )

    def test_one_lap_vsc_stop_uses_reduced_loss_before_green_returns(self) -> None:
        config = replace(
            self.config,
            race_control_events=(
                RaceControlEvent(1, RaceControlState.VSC, 1),
            ),
        )
        environment = MultiCarRaceEnvironment(config, three_entries())
        environment.reset(starting_tires())

        vsc_lap = environment.step(
            {
                "car_1": Pit("M1"),
                "car_2": StayOut(),
                "car_3": StayOut(),
            }
        )

        self.assertEqual(vsc_lap.for_car("car_1").record.pit_loss, 3.0)
        self.assertEqual(vsc_lap.for_car("car_1").record.total_time, 133.0)
        self.assertEqual(vsc_lap.for_car("car_2").record.total_time, 130.0)
        self.assertEqual(
            vsc_lap.observation.shared.race_control.state,
            RaceControlState.GREEN,
        )
        self.assertEqual(
            vsc_lap.ending_classification.for_car("car_1").gap_to_leader,
            3.0,
        )

    def test_reset_and_step_require_exact_car_keys(self) -> None:
        incomplete = starting_tires()
        incomplete.pop("car_3")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.environment.reset(incomplete)

        self.environment.reset(starting_tires())
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.environment.step(
                {
                    "car_1": StayOut(),
                    "car_2": StayOut(),
                    "car_3": StayOut(),
                    "car_4": StayOut(),
                }
            )

    def test_one_illegal_action_rejects_the_entire_joint_lap(self) -> None:
        before_observation = self.environment.reset(starting_tires())
        before_state = self.environment.state

        with self.assertRaisesRegex(ValueError, "car_3"):
            self.environment.step(
                {
                    "car_1": StayOut(),
                    "car_2": Pit("M1"),
                    "car_3": Pit("H1"),
                }
            )

        self.assertEqual(self.environment.state, before_state)
        self.assertEqual(self.environment.observe(), before_observation)
        self.assertEqual(self.environment.history, ())

    def test_opponents_expose_public_but_not_private_tire_state(self) -> None:
        observation = self.environment.reset(starting_tires())
        first_view = observation.for_car("car_1")

        self.assertEqual(len(first_view.competitors), 2)
        competitor = first_view.competitors[0]
        self.assertTrue(hasattr(competitor, "current_compound"))
        self.assertTrue(hasattr(competitor, "tire_stint_laps"))
        self.assertFalse(hasattr(competitor, "effective_wear_units"))
        self.assertFalse(hasattr(competitor, "remaining_tire_sets"))
        self.assertFalse(hasattr(competitor, "elapsed_time"))

    def test_starting_offsets_are_preserved_independently(self) -> None:
        entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.0),
            CarEntry("car_2", "Second Car", initial_time_offset=0.2),
            CarEntry("car_3", "Third Car", initial_time_offset=0.4),
        )
        environment = MultiCarRaceEnvironment(self.config, entries)
        observation = environment.reset(starting_tires())

        self.assertEqual(observation.for_car("car_1").own.elapsed_time, 0.0)
        self.assertEqual(observation.for_car("car_2").own.elapsed_time, 0.2)
        self.assertEqual(observation.for_car("car_3").own.elapsed_time, 0.4)

    def test_failed_reset_is_atomic(self) -> None:
        original = self.environment.reset(starting_tires())
        invalid = starting_tires()
        invalid["car_3"] = SelectStartingTire("UNKNOWN")

        with self.assertRaises(ValueError):
            self.environment.reset(invalid)

        self.assertEqual(self.environment.observe(), original)
        self.assertEqual(self.environment.state.lap, 1)


class MultiCarExecutionTests(unittest.TestCase):
    def test_cars_can_use_different_compounds_and_pit_together(self) -> None:
        config = tied_three_lap_config()
        environment = MultiCarRaceEnvironment(config, three_entries())
        environment.reset(
            {
                "car_1": SelectStartingTire("S1"),
                "car_2": SelectStartingTire("M1"),
                "car_3": SelectStartingTire("H1"),
            }
        )
        result = environment.step(
            {
                "car_1": Pit("M1"),
                "car_2": Pit("H1"),
                "car_3": Pit("S1"),
            }
        )

        self.assertEqual(
            tuple(item.record.compound.value for item in result.car_results),
            ("Soft", "Medium", "Hard"),
        )
        self.assertEqual(
            tuple(
                result.observation.for_car(entry.car_id).own.current_tire_set_id
                for entry in three_entries()
            ),
            ("M1", "H1", "S1"),
        )
        self.assertTrue(all(item.record.pit_loss == 5.0 for item in result.car_results))

    def test_three_cars_advance_and_finish_on_one_shared_clock(self) -> None:
        config = tied_three_lap_config()
        environment = MultiCarRaceEnvironment(config, three_entries())
        environment.reset(starting_tires())

        first = environment.step({car.car_id: StayOut() for car in three_entries()})
        self.assertEqual(first.completed_lap, 1)
        self.assertEqual(first.observation.shared.lap, 2)
        self.assertTrue(all(car.strategy_state.lap == 2 for car in environment.state.cars))

        second = environment.step({car.car_id: Pit("M1") for car in three_entries()})
        self.assertTrue(all(result.record.pit_loss == 5.0 for result in second.car_results))
        self.assertTrue(
            all(
                second.observation.for_car(car.car_id).own.current_tire_set_id == "M1"
                for car in three_entries()
            )
        )
        final = environment.step({car.car_id: StayOut() for car in three_entries()})
        self.assertTrue(final.finished)

        result = environment.result()
        self.assertEqual(len(result.shared_lap_history), 3)
        for entry in three_entries():
            car_result = result.for_car(entry.car_id)
            self.assertTrue(car_result.legal_finish)
            self.assertEqual(len(car_result.lap_history), 3)
            self.assertEqual(car_result.total_time, 305.0)

    def test_car_specific_performance_changes_only_that_car(self) -> None:
        config = tied_three_lap_config()
        entries = (
            CarEntry(
                "car_1",
                "First Car",
                CarPerformanceParameters(clean_air_pace_offset=-0.2),
            ),
            CarEntry("car_2", "Second Car"),
            CarEntry("car_3", "Third Car"),
        )
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(starting_tires())
        lap = environment.step({entry.car_id: StayOut() for entry in entries})

        self.assertEqual(lap.for_car("car_1").record.total_time, 99.8)
        self.assertEqual(lap.for_car("car_2").record.total_time, 100.0)
        self.assertEqual(lap.for_car("car_3").record.total_time, 100.0)

    def test_interaction_free_result_matches_three_single_car_environments(self) -> None:
        config = tied_three_lap_config()
        multi = MultiCarRaceEnvironment(config, three_entries())
        multi.reset(starting_tires())
        singles = {
            entry.car_id: FullRaceEnvironment(config) for entry in three_entries()
        }
        for environment in singles.values():
            environment.reset(SelectStartingTire("H1"))

        joint_actions = (
            {entry.car_id: StayOut() for entry in three_entries()},
            {entry.car_id: Pit("M1") for entry in three_entries()},
            {entry.car_id: StayOut() for entry in three_entries()},
        )
        for actions in joint_actions:
            multi_step = multi.step(actions)
            for car_id, single in singles.items():
                single_step = single.step(actions[car_id])
                self.assertEqual(
                    multi_step.for_car(car_id).record,
                    single_step.completed_lap,
                )

        for car_id, single in singles.items():
            self.assertEqual(multi.result().for_car(car_id), single.result())

    def test_result_lifecycle_and_determinism(self) -> None:
        config = tied_three_lap_config()
        environments = [
            MultiCarRaceEnvironment(config, three_entries()) for _ in range(2)
        ]
        actions = (
            {entry.car_id: StayOut() for entry in three_entries()},
            {entry.car_id: Pit("M1") for entry in three_entries()},
            {entry.car_id: StayOut() for entry in three_entries()},
        )
        for environment in environments:
            environment.reset(starting_tires())
            with self.assertRaisesRegex(RuntimeError, "before the finish"):
                environment.result()
            for joint_action in actions:
                environment.step(joint_action)
            with self.assertRaisesRegex(RuntimeError, "finished"):
                environment.step(actions[-1])

        self.assertEqual(environments[0].state, environments[1].state)
        self.assertEqual(environments[0].result(), environments[1].result())


class MultiCarClassificationTests(unittest.TestCase):
    def test_initial_offsets_define_grid_order_and_gaps(self) -> None:
        config = tied_three_lap_config()
        entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.4),
            CarEntry("car_2", "Second Car", initial_time_offset=0.0),
            CarEntry("car_3", "Third Car", initial_time_offset=0.2),
        )
        observation = MultiCarRaceEnvironment(config, entries).reset(starting_tires())
        classification = observation.shared.classification

        self.assertEqual(
            tuple(car.car_id for car in classification.ordered_cars),
            ("car_2", "car_3", "car_1"),
        )
        self.assertEqual(
            tuple(car.position for car in classification.ordered_cars),
            (1, 2, 3),
        )
        self.assertEqual(classification.for_car("car_2").gap_to_leader, 0.0)
        self.assertAlmostEqual(
            classification.for_car("car_3").gap_to_car_ahead,
            0.2,
        )
        self.assertAlmostEqual(
            classification.for_car("car_1").gap_to_leader,
            0.4,
        )
        self.assertTrue(
            all(car.position_change == 0 for car in classification.ordered_cars)
        )

    def test_pit_stop_updates_order_gaps_and_position_changes(self) -> None:
        config = tied_three_lap_config()
        entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.0),
            CarEntry("car_2", "Second Car", initial_time_offset=1.0),
            CarEntry("car_3", "Third Car", initial_time_offset=2.0),
        )
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(starting_tires())
        lap = environment.step(
            {
                "car_1": Pit("M1"),
                "car_2": StayOut(),
                "car_3": StayOut(),
            }
        )
        classification = lap.ending_classification

        self.assertEqual(
            tuple(car.car_id for car in classification.ordered_cars),
            ("car_2", "car_3", "car_1"),
        )
        self.assertEqual(classification.for_car("car_2").position_change, 1)
        self.assertEqual(classification.for_car("car_3").position_change, 1)
        self.assertEqual(classification.for_car("car_1").position_change, -2)
        self.assertEqual(classification.for_car("car_3").gap_to_car_ahead, 1.0)
        self.assertEqual(classification.for_car("car_1").gap_to_car_ahead, 3.0)
        self.assertEqual(classification.for_car("car_1").gap_to_leader, 4.0)

    def test_faster_normal_lap_temporarily_causes_timing_overtake(self) -> None:
        config = tied_three_lap_config()
        entries = (
            CarEntry("car_1", "First Car"),
            CarEntry(
                "car_2",
                "Second Car",
                CarPerformanceParameters(clean_air_pace_offset=-1.0),
                initial_time_offset=0.3,
            ),
            CarEntry("car_3", "Third Car", initial_time_offset=2.0),
        )
        environment = MultiCarRaceEnvironment(config, entries)
        environment.reset(starting_tires())
        lap = environment.step({entry.car_id: StayOut() for entry in entries})

        self.assertEqual(
            tuple(car.car_id for car in lap.ending_classification.ordered_cars),
            ("car_2", "car_1", "car_3"),
        )
        self.assertEqual(lap.ending_classification.for_car("car_2").position_change, 1)
        self.assertEqual(lap.ending_classification.for_car("car_1").position_change, -1)

    def test_equal_times_preserve_previous_order(self) -> None:
        config = tied_three_lap_config()
        environment = MultiCarRaceEnvironment(config, three_entries())
        initial = environment.reset(starting_tires()).shared.classification
        after = environment.step(
            {entry.car_id: StayOut() for entry in three_entries()}
        ).ending_classification

        self.assertEqual(
            tuple(car.car_id for car in initial.ordered_cars),
            tuple(car.car_id for car in after.ordered_cars),
        )
        self.assertTrue(all(car.position_change == 0 for car in after.ordered_cars))

    def test_adjacent_gaps_sum_to_gap_to_leader(self) -> None:
        config = tied_three_lap_config()
        entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.0),
            CarEntry("car_2", "Second Car", initial_time_offset=0.7),
            CarEntry("car_3", "Third Car", initial_time_offset=2.1),
        )
        observation = MultiCarRaceEnvironment(config, entries).reset(starting_tires())
        first, second, third = observation.shared.classification.ordered_cars

        self.assertIsNone(first.gap_to_car_ahead)
        self.assertIsNone(third.gap_to_car_behind)
        self.assertAlmostEqual(
            third.gap_to_leader,
            second.gap_to_car_ahead + third.gap_to_car_ahead,
        )
        self.assertEqual(first.gap_to_car_behind, second.gap_to_car_ahead)
        self.assertEqual(second.gap_to_car_behind, third.gap_to_car_ahead)

    def test_all_teams_receive_same_public_classification_and_final_order(self) -> None:
        config = tied_three_lap_config()
        environment = MultiCarRaceEnvironment(config, three_entries())
        observation = environment.reset(starting_tires())
        self.assertTrue(
            all(
                view.shared.classification == observation.shared.classification
                for view in observation.team_views
            )
        )
        environment.step({entry.car_id: StayOut() for entry in three_entries()})
        environment.step({entry.car_id: Pit("M1") for entry in three_entries()})
        environment.step({entry.car_id: StayOut() for entry in three_entries()})
        result = environment.result()

        self.assertEqual(result.final_classification.completed_lap, 3)
        self.assertEqual(
            tuple(car.position for car in result.final_classification.ordered_cars),
            (1, 2, 3),
        )


if __name__ == "__main__":
    unittest.main()
