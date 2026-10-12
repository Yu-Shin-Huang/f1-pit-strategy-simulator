import unittest
from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters,
    DriverPaceMode,
    SelectStartingTire,
    create_initial_state,
    standard_pace_mode_models,
)
from full_race.physics import (
    calculate_lap_time,
    shared_fuel_penalty,
    tire_degradation,
    warmup_penalty,
)
from models import TireCompound
from tests.test_full_race_models import sample_config


class SharedFuelTests(unittest.TestCase):
    def test_full_loss_on_lap_one_and_one_fraction_on_final_lap(self) -> None:
        config = sample_config(race_laps=10, lap_1_fuel_time_loss=5.0)
        self.assertAlmostEqual(shared_fuel_penalty(config, 1), 5.0)
        self.assertAlmostEqual(shared_fuel_penalty(config, 2), 4.5)
        self.assertAlmostEqual(shared_fuel_penalty(config, 10), 0.5)

    def test_zero_configured_fuel_loss_stays_zero(self) -> None:
        config = sample_config(lap_1_fuel_time_loss=0.0)
        for lap in range(1, config.race_laps + 1):
            self.assertEqual(shared_fuel_penalty(config, lap), 0.0)

    def test_lap_outside_race_is_rejected(self) -> None:
        config = sample_config()
        for invalid_lap in (0, config.race_laps + 1):
            with self.assertRaisesRegex(ValueError, "scheduled race"):
                shared_fuel_penalty(config, invalid_lap)


class DegradationTests(unittest.TestCase):
    def test_degradation_matches_hand_calculation(self) -> None:
        medium = sample_config().compound_model(TireCompound.MEDIUM)
        self.assertEqual(tire_degradation(medium, 0), 0.0)
        self.assertAlmostEqual(tire_degradation(medium, 1), 0.051)
        self.assertAlmostEqual(tire_degradation(medium, 10), 0.6)

    def test_negative_tire_age_is_rejected(self) -> None:
        soft = sample_config().compound_model(TireCompound.SOFT)
        with self.assertRaisesRegex(ValueError, "non-negative"):
            tire_degradation(soft, -1)


class WarmupTests(unittest.TestCase):
    def test_profile_returns_each_penalty_then_zero(self) -> None:
        hard = sample_config().compound_model(TireCompound.HARD)
        self.assertEqual(warmup_penalty(hard, 0), 1.0)
        self.assertEqual(warmup_penalty(hard, 1), 0.5)
        self.assertEqual(warmup_penalty(hard, 2), 0.0)
        self.assertEqual(warmup_penalty(hard, 3), 0.0)

    def test_negative_step_is_rejected(self) -> None:
        hard = sample_config().compound_model(TireCompound.HARD)
        with self.assertRaisesRegex(ValueError, "non-negative"):
            warmup_penalty(hard, -1)


class LapTimeTests(unittest.TestCase):
    def test_complete_breakdown_matches_hand_calculation(self) -> None:
        config = sample_config(race_laps=10, lap_1_fuel_time_loss=5.0)
        state = create_initial_state(config, SelectStartingTire("M1"))
        state = replace(
            state,
            lap=2,
            current_tire_age=10,
            effective_wear_units=1000,
            warmup_step=1,
        )

        result = calculate_lap_time(config, state)

        self.assertEqual(result.track_base_time, 90.0)
        self.assertEqual(result.fuel_penalty, 4.5)
        self.assertEqual(result.compound_pace_offset, 0.2)
        self.assertEqual(result.car_pace_offset, 0.0)
        self.assertAlmostEqual(result.degradation_loss, 0.6)
        self.assertEqual(result.warmup_loss, 0.3)
        self.assertAlmostEqual(result.total_time, 95.6)

    def test_prepared_starting_tire_has_no_warmup_loss(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("H1"))
        result = calculate_lap_time(config, state)
        self.assertEqual(result.warmup_loss, 0.0)

    def test_used_tire_initial_age_affects_first_lap(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("M2"))
        result = calculate_lap_time(config, state)
        medium = config.compound_model(TireCompound.MEDIUM)
        self.assertEqual(state.current_tire_age, 2)
        self.assertAlmostEqual(
            result.degradation_loss,
            medium.alpha * 2 + medium.beta * 2**2,
        )

    def test_car_performance_adjusts_only_its_owned_components(self) -> None:
        config = sample_config(race_laps=10, lap_1_fuel_time_loss=5.0)
        state = replace(
            create_initial_state(config, SelectStartingTire("M1")),
            lap=2,
            current_tire_age=10,
            effective_wear_units=1000,
            warmup_step=1,
        )
        performance = CarPerformanceParameters(
            clean_air_pace_offset=-0.15,
            degradation_multiplier=0.9,
            warmup_multiplier=1.2,
        )

        result = calculate_lap_time(config, state, performance)

        self.assertEqual(result.track_base_time, 90.0)
        self.assertEqual(result.fuel_penalty, 4.5)
        self.assertEqual(result.compound_pace_offset, 0.2)
        self.assertEqual(result.car_pace_offset, -0.15)
        self.assertAlmostEqual(result.degradation_loss, 0.54)
        self.assertAlmostEqual(result.warmup_loss, 0.36)
        self.assertAlmostEqual(result.total_time, 95.45)

    def test_prepared_starting_tire_waives_adjusted_warmup_too(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("H1"))
        result = calculate_lap_time(
            config,
            state,
            CarPerformanceParameters(warmup_multiplier=4.0),
        )
        self.assertEqual(result.warmup_loss, 0.0)

    def test_degradation_uses_effective_wear_instead_of_physical_age(self) -> None:
        config = sample_config()
        state = replace(
            create_initial_state(config, SelectStartingTire("M1")),
            current_tire_age=10,
            effective_wear_units=500,
        )
        result = calculate_lap_time(config, state)
        medium = config.compound_model(TireCompound.MEDIUM)
        self.assertAlmostEqual(
            result.degradation_loss,
            medium.alpha * 5 + medium.beta * 5**2,
        )

    def test_push_and_conserve_adjust_immediate_lap_time(self) -> None:
        config = replace(
            sample_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        state = create_initial_state(config, SelectStartingTire("S1"))
        conserve = calculate_lap_time(
            config, state, pace_mode=DriverPaceMode.CONSERVE
        )
        normal = calculate_lap_time(
            config, state, pace_mode=DriverPaceMode.NORMAL
        )
        push = calculate_lap_time(
            config, state, pace_mode=DriverPaceMode.PUSH
        )
        self.assertAlmostEqual(conserve.total_time - normal.total_time, 0.25)
        self.assertAlmostEqual(push.total_time - normal.total_time, -0.20)


if __name__ == "__main__":
    unittest.main()
