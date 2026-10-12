import unittest
from dataclasses import replace

from full_race.environment import (
    CarPerformanceParameters,
    FullRaceEnvironment,
)
from full_race.models import (
    DriverPaceMode,
    Pit,
    RaceRules,
    SelectStartingTire,
    StayOut,
    TireSet,
    create_initial_state,
    standard_pace_mode_models,
)
from full_race.physics import calculate_lap_time
from models import TireCompound
from tests.test_full_race_solver import forced_two_stop_config, tied_three_lap_config


class CarPerformanceParameterTests(unittest.TestCase):
    def test_phase_two_baseline_uses_neutral_parameters(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        self.assertEqual(environment.car_performance, CarPerformanceParameters())

    def test_non_neutral_parameters_change_authoritative_lap_time(self) -> None:
        config = tied_three_lap_config()
        performance = CarPerformanceParameters(clean_air_pace_offset=-0.2)
        environment = FullRaceEnvironment(config, performance)
        environment.reset(SelectStartingTire("H1"))
        lap = environment.step(StayOut()).completed_lap
        self.assertEqual(lap.time_breakdown.car_pace_offset, -0.2)
        self.assertAlmostEqual(lap.total_time, 99.8)

    def test_public_observation_does_not_expose_car_performance(self) -> None:
        environment = FullRaceEnvironment(
            tied_three_lap_config(),
            CarPerformanceParameters(degradation_multiplier=1.1),
        )
        environment.reset(SelectStartingTire("H1"))
        public = environment.public_observe()
        self.assertFalse(hasattr(public, "car_performance"))
        self.assertFalse(hasattr(public, "degradation_multiplier"))

    def test_invalid_performance_multipliers_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive"):
            CarPerformanceParameters(degradation_multiplier=0.0)


class EnvironmentLifecycleTests(unittest.TestCase):
    def test_use_before_reset_is_rejected(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        with self.assertRaisesRegex(RuntimeError, "reset"):
            environment.observe()
        with self.assertRaisesRegex(RuntimeError, "reset"):
            environment.step(StayOut())

    def test_reset_creates_prepared_lap_one_team_observation(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        observation = environment.reset(SelectStartingTire("M1"))
        self.assertEqual(observation.public.lap, 1)
        self.assertEqual(observation.public.tire_stint_laps, 0)
        self.assertEqual(observation.current_tire_set_id, "M1")
        self.assertEqual(observation.physical_tire_age, 0)
        self.assertNotIn("M1", {tire.set_id for tire in observation.remaining_tire_sets})
        self.assertEqual(environment.elapsed_time, 0.0)
        self.assertEqual(environment.history, ())

    def test_public_observation_hides_private_tire_state(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        environment.reset(SelectStartingTire("M1"))
        public = environment.public_observe()
        self.assertFalse(hasattr(public, "current_tire_set_id"))
        self.assertFalse(hasattr(public, "remaining_tire_sets"))
        self.assertFalse(hasattr(public, "warmup_step"))
        self.assertFalse(hasattr(public, "effective_tire_wear"))
        self.assertFalse(hasattr(public, "effective_wear_units"))

    def test_reset_clears_an_existing_race(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        environment.reset(SelectStartingTire("S1"))
        environment.step(StayOut())
        observation = environment.reset(SelectStartingTire("H1"))
        self.assertEqual(observation.public.lap, 1)
        self.assertEqual(observation.current_tire_set_id, "H1")
        self.assertEqual(environment.elapsed_time, 0.0)
        self.assertEqual(environment.history, ())


class EnvironmentStepTests(unittest.TestCase):
    def test_stay_out_executes_one_lap_and_advances_age(self) -> None:
        config = tied_three_lap_config()
        environment = FullRaceEnvironment(config)
        observation = environment.reset(SelectStartingTire("H1"))
        expected = calculate_lap_time(
            config,
            create_initial_state(config, SelectStartingTire("H1")),
        ).total_time
        result = environment.step(StayOut())
        self.assertEqual(result.completed_lap.lap, 1)
        self.assertEqual(result.completed_lap.total_time, expected)
        self.assertEqual(result.observation.public.lap, 2)
        self.assertEqual(result.observation.public.tire_stint_laps, 1)
        self.assertEqual(result.observation.physical_tire_age, 1)
        self.assertEqual(observation.physical_tire_age, 0)

    def test_pit_lap_uses_old_tire_and_new_tire_starts_next_lap(self) -> None:
        config = tied_three_lap_config()
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("H1"))
        result = environment.step(Pit("M1"))
        self.assertEqual(result.completed_lap.lap, 1)
        self.assertEqual(result.completed_lap.tire_set_id, "H1")
        self.assertEqual(result.completed_lap.pit_loss, config.pit_loss)
        self.assertEqual(result.observation.public.lap, 2)
        self.assertEqual(result.observation.current_tire_set_id, "M1")
        self.assertEqual(result.observation.public.tire_stint_laps, 0)

    def test_environment_records_mode_and_private_effective_wear(self) -> None:
        config = replace(
            tied_three_lap_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        environment = FullRaceEnvironment(config)
        initial = environment.reset(SelectStartingTire("H1"))
        self.assertEqual(initial.effective_wear_units, 0)
        step = environment.step(StayOut(DriverPaceMode.PUSH))
        self.assertEqual(step.completed_lap.action.mode, DriverPaceMode.PUSH)
        self.assertEqual(step.completed_lap.effective_wear_units_at_start, 0)
        self.assertEqual(step.completed_lap.wear_increment_units, 130)
        self.assertEqual(step.observation.effective_wear_units, 130)
        self.assertEqual(step.observation.public.tire_stint_laps, 1)

    def test_illegal_action_does_not_mutate_environment(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        before = environment.reset(SelectStartingTire("H1"))
        with self.assertRaisesRegex(ValueError, "not legal"):
            environment.step(Pit("H1"))
        self.assertEqual(environment.observe(), before)
        self.assertEqual(environment.elapsed_time, 0.0)
        self.assertEqual(environment.history, ())


class EnvironmentFinishTests(unittest.TestCase):
    def test_legal_race_finishes_with_complete_history(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        environment.reset(SelectStartingTire("H1"))
        environment.step(StayOut())
        environment.step(Pit("M1"))
        final_step = environment.step(StayOut())
        result = environment.result()
        self.assertTrue(final_step.finished)
        self.assertTrue(result.legal_finish)
        self.assertEqual(len(result.lap_history), 3)
        self.assertEqual(result.total_time, 305.0)
        self.assertEqual(result.final_state.lap, 4)

    def test_physical_finish_can_be_illegal_under_compound_rule(self) -> None:
        config = replace(tied_three_lap_config(), race_laps=1)
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("S1"))
        environment.step(StayOut())
        self.assertTrue(environment.finished)
        self.assertFalse(environment.result().legal_finish)

    def test_result_before_finish_and_step_after_finish_are_rejected(self) -> None:
        config = replace(tied_three_lap_config(), race_laps=1)
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("S1"))
        with self.assertRaisesRegex(RuntimeError, "before the finish"):
            environment.result()
        environment.step(StayOut())
        with self.assertRaisesRegex(RuntimeError, "finished"):
            environment.step(StayOut())

    def test_identical_action_sequences_replay_deterministically(self) -> None:
        results = []
        for _ in range(2):
            environment = FullRaceEnvironment(tied_three_lap_config())
            environment.reset(SelectStartingTire("H1"))
            for action in (StayOut(), Pit("M1"), StayOut()):
                environment.step(action)
            results.append(environment.result())
        self.assertEqual(results[0], results[1])


class RepeatedPitStopTests(unittest.TestCase):
    def test_two_stop_race_resets_tires_and_warmup_after_each_stop(self) -> None:
        config = forced_two_stop_config()
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("S1"))

        first_pit = environment.step(Pit("M1"))
        self.assertEqual(first_pit.observation.public.lap, 2)
        self.assertEqual(first_pit.observation.current_tire_set_id, "M1")
        self.assertEqual(first_pit.observation.physical_tire_age, 0)
        self.assertEqual(first_pit.observation.public.stops_completed, 1)
        self.assertNotIn(
            "M1",
            {tire.set_id for tire in first_pit.observation.remaining_tire_sets},
        )

        medium_out_lap = environment.step(StayOut())
        self.assertEqual(medium_out_lap.completed_lap.time_breakdown.warmup_loss, 0.4)
        second_pit = environment.step(Pit("H1"))
        self.assertEqual(second_pit.observation.public.lap, 4)
        self.assertEqual(second_pit.observation.current_tire_set_id, "H1")
        self.assertEqual(second_pit.observation.physical_tire_age, 0)
        self.assertEqual(second_pit.observation.public.stops_completed, 2)
        self.assertEqual(second_pit.observation.remaining_tire_sets, ())

        hard_out_lap = environment.step(StayOut())
        self.assertEqual(hard_out_lap.completed_lap.time_breakdown.warmup_loss, 0.6)
        environment.step(StayOut())
        environment.step(StayOut())
        result = environment.result()
        self.assertTrue(result.legal_finish)
        self.assertEqual(result.final_state.stops_completed, 2)
        self.assertEqual(sum(record.pit_loss for record in result.lap_history), 10.0)
        self.assertEqual(
            [record.lap for record in result.lap_history if isinstance(record.action, Pit)],
            [1, 3],
        )

    def test_illegal_second_stop_leaves_environment_unchanged(self) -> None:
        config = replace(
            forced_two_stop_config(),
            rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=1),
        )
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("S1"))
        environment.step(Pit("M1"))
        before = environment.observe()
        history_before = environment.history
        elapsed_before = environment.elapsed_time

        with self.assertRaisesRegex(ValueError, "not legal"):
            environment.step(Pit("H1"))

        self.assertEqual(environment.observe(), before)
        self.assertEqual(environment.history, history_before)
        self.assertEqual(environment.elapsed_time, elapsed_before)

    def test_consumed_and_same_compound_sets_are_rejected(self) -> None:
        base = forced_two_stop_config()
        config = replace(
            base,
            tire_sets=base.tire_sets + (TireSet("M2", TireCompound.MEDIUM),),
        )
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("M1"))
        before = environment.observe()
        with self.assertRaisesRegex(ValueError, "not legal"):
            environment.step(Pit("M2"))
        self.assertEqual(environment.observe(), before)

        environment.reset(SelectStartingTire("S1"))
        environment.step(Pit("M1"))
        with self.assertRaisesRegex(ValueError, "not legal"):
            environment.step(Pit("M1"))

    def test_environment_can_execute_three_stops_with_four_physical_sets(self) -> None:
        base = forced_two_stop_config()
        config = replace(
            base,
            tire_sets=base.tire_sets + (TireSet("M2", TireCompound.MEDIUM),),
            rules=RaceRules(minimum_distinct_dry_compounds=3, maximum_stops=3),
        )
        environment = FullRaceEnvironment(config)
        environment.reset(SelectStartingTire("S1"))
        for action in (
            Pit("M1"),
            Pit("H1"),
            Pit("M2"),
            StayOut(),
            StayOut(),
            StayOut(),
        ):
            environment.step(action)

        result = environment.result()
        self.assertTrue(result.legal_finish)
        self.assertEqual(result.final_state.stops_completed, 3)
        self.assertEqual(result.final_state.current_tire.set_id, "M2")
        self.assertEqual(sum(record.pit_loss for record in result.lap_history), 15.0)
        self.assertEqual(
            [record.resulting_state.current_tire.set_id for record in result.lap_history[:3]],
            ["M1", "H1", "M2"],
        )


if __name__ == "__main__":
    unittest.main()
