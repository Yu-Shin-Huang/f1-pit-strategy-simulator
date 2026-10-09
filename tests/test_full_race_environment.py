import unittest
from dataclasses import replace

from full_race.environment import (
    CarPerformanceParameters,
    FullRaceEnvironment,
)
from full_race.models import (
    Pit,
    SelectStartingTire,
    StayOut,
    create_initial_state,
)
from full_race.physics import calculate_lap_time
from tests.test_full_race_solver import tied_three_lap_config


class CarPerformanceParameterTests(unittest.TestCase):
    def test_phase_two_baseline_uses_neutral_parameters(self) -> None:
        environment = FullRaceEnvironment(tied_three_lap_config())
        self.assertEqual(environment.car_performance, CarPerformanceParameters())

    def test_non_neutral_parameters_are_reserved_for_phase_two_four(self) -> None:
        with self.assertRaisesRegex(ValueError, "Phase 2.4"):
            FullRaceEnvironment(
                tied_three_lap_config(),
                CarPerformanceParameters(degradation_multiplier=1.1),
            )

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


if __name__ == "__main__":
    unittest.main()
