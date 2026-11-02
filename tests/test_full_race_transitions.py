import unittest
from dataclasses import replace

from full_race.models import (
    DriverPaceMode,
    Pit,
    RaceControlState,
    RaceControlStatus,
    RaceRules,
    SelectStartingTire,
    StayOut,
    create_initial_state,
    legal_race_actions,
    standard_pace_mode_models,
)
from full_race.physics import calculate_lap_time
from full_race.transitions import advance_warmup_step, transition
from models import TireCompound
from tests.test_full_race_models import sample_config


class WarmupTransitionTests(unittest.TestCase):
    def test_warmup_step_advances_and_caps(self) -> None:
        self.assertEqual(advance_warmup_step(2, 0), 1)
        self.assertEqual(advance_warmup_step(2, 1), 2)
        self.assertEqual(advance_warmup_step(2, 2), 2)
        self.assertEqual(advance_warmup_step(2, 10), 2)

    def test_negative_warmup_input_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "non-negative"):
            advance_warmup_step(2, -1)


class StayOutTransitionTests(unittest.TestCase):
    def test_vsc_uses_controlled_time_and_reduced_normal_wear(self) -> None:
        config = replace(
            sample_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        state = create_initial_state(config, SelectStartingTire("S1"))

        result = transition(
            config,
            state,
            StayOut(DriverPaceMode.PUSH),
            race_control_status=RaceControlStatus(RaceControlState.VSC, 0, False),
        )

        self.assertEqual(result.lap_time.total_time, 125.0)
        self.assertEqual(result.wear_increment_units, 50)
        self.assertEqual(result.next_state.current_tire_age, 1)
        self.assertEqual(result.next_state.effective_wear_units, 50)

    def test_stay_out_advances_lap_age_and_warmup_only(self) -> None:
        config = sample_config()
        original = create_initial_state(config, SelectStartingTire("H1"))
        original = replace(original, warmup_step=0)
        expected_lap_time = calculate_lap_time(config, original)

        result = transition(config, original, StayOut())

        self.assertEqual(result.lap_time, expected_lap_time)
        self.assertEqual(result.pit_loss, 0.0)
        self.assertEqual(result.immediate_time, expected_lap_time.total_time)
        self.assertEqual(result.next_state.lap, 2)
        self.assertEqual(result.next_state.current_tire, original.current_tire)
        self.assertEqual(result.next_state.current_tire_age, 1)
        self.assertEqual(result.next_state.warmup_step, 1)
        self.assertEqual(result.next_state.remaining_tires, original.remaining_tires)
        self.assertEqual(result.next_state.compounds_used, original.compounds_used)
        self.assertEqual(result.next_state.stops_completed, 0)

    def test_fully_warm_step_remains_canonical(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("H1"))
        self.assertEqual(state.warmup_step, 2)
        result = transition(config, state, StayOut())
        self.assertEqual(result.next_state.warmup_step, 2)

    def test_transition_does_not_mutate_original_state(self) -> None:
        config = sample_config()
        original = create_initial_state(config, SelectStartingTire("S1"))
        snapshot = original
        transition(config, original, StayOut())
        self.assertEqual(original, snapshot)

    def test_modes_advance_physical_age_once_but_wear_differently(self) -> None:
        config = replace(
            sample_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        initial = create_initial_state(config, SelectStartingTire("S1"))
        expectations = {
            DriverPaceMode.CONSERVE: 80,
            DriverPaceMode.NORMAL: 100,
            DriverPaceMode.PUSH: 130,
        }
        for mode, wear in expectations.items():
            with self.subTest(mode=mode):
                result = transition(config, initial, StayOut(mode))
                self.assertEqual(result.next_state.current_tire_age, 1)
                self.assertEqual(result.next_state.effective_wear_units, wear)
                self.assertEqual(result.wear_increment_units, wear)

    def test_push_wear_affects_the_following_lap_not_current_lap(self) -> None:
        config = replace(
            sample_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        initial = create_initial_state(config, SelectStartingTire("S1"))
        push = transition(config, initial, StayOut(DriverPaceMode.PUSH))
        self.assertEqual(push.lap_time.degradation_loss, 0.0)
        following = calculate_lap_time(config, push.next_state)
        self.assertAlmostEqual(
            following.degradation_loss,
            0.10 * 1.3 + 0.005 * 1.3**2,
        )


class PitTransitionTests(unittest.TestCase):
    def test_vsc_pit_loss_belongs_to_the_current_controlled_lap(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))

        result = transition(
            config,
            state,
            Pit("H1"),
            race_control_status=RaceControlStatus(RaceControlState.VSC, 0, False),
        )

        self.assertEqual(result.lap_time.total_time, 125.0)
        self.assertEqual(result.pit_loss, 12.0)
        self.assertEqual(result.immediate_time, 137.0)
        self.assertEqual(result.next_state.lap, 2)
        self.assertEqual(result.next_state.current_tire.set_id, "H1")
    def test_pit_completes_current_lap_on_old_tire_and_adds_loss(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        old_tire_lap = calculate_lap_time(config, state)

        result = transition(config, state, Pit("H1"))

        self.assertEqual(result.lap_time, old_tire_lap)
        self.assertEqual(result.pit_loss, config.pit_loss)
        self.assertAlmostEqual(
            result.immediate_time, old_tire_lap.total_time + config.pit_loss
        )
        self.assertEqual(result.next_state.lap, 2)
        self.assertEqual(result.next_state.current_tire.set_id, "H1")
        self.assertEqual(result.next_state.current_tire_age, 0)
        self.assertEqual(result.next_state.warmup_step, 0)
        self.assertEqual(result.next_state.stops_completed, 1)
        self.assertEqual(
            result.next_state.compounds_used,
            frozenset({TireCompound.SOFT, TireCompound.HARD}),
        )
        self.assertFalse(result.next_state.remaining_tires.contains("H1"))
        self.assertFalse(result.next_state.remaining_tires.contains("S1"))

    def test_used_selected_set_retains_initial_age(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        result = transition(config, state, Pit("M2"))
        self.assertEqual(result.next_state.current_tire_age, 2)
        self.assertEqual(result.next_state.effective_wear_units, 200)
        self.assertEqual(result.next_state.warmup_step, 0)

    def test_pit_resets_wear_even_when_pushing_on_in_lap(self) -> None:
        config = replace(
            sample_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        state = replace(
            create_initial_state(config, SelectStartingTire("S1")),
            current_tire_age=5,
            effective_wear_units=650,
        )
        result = transition(
            config,
            state,
            Pit("H1", DriverPaceMode.PUSH),
        )
        self.assertEqual(result.wear_increment_units, 130)
        self.assertEqual(result.next_state.current_tire_age, 0)
        self.assertEqual(result.next_state.effective_wear_units, 0)

    def test_pit_transition_does_not_mutate_original_inventory(self) -> None:
        config = sample_config()
        original = create_initial_state(config, SelectStartingTire("S1"))
        original_inventory = original.remaining_tires
        transition(config, original, Pit("H1"))
        self.assertEqual(original.remaining_tires, original_inventory)
        self.assertTrue(original.remaining_tires.contains("H1"))


class IllegalAndTerminalTransitionTests(unittest.TestCase):
    def test_unknown_or_consumed_set_is_rejected(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        for action in (Pit("UNKNOWN"), Pit("S1")):
            with self.assertRaisesRegex(ValueError, "not legal"):
                transition(config, state, action)

    def test_same_compound_stop_is_rejected(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("M1"))
        with self.assertRaisesRegex(ValueError, "not legal"):
            transition(config, state, Pit("M2"))

    def test_stop_beyond_limit_is_rejected(self) -> None:
        config = sample_config(rules=RaceRules(maximum_stops=1))
        state = create_initial_state(config, SelectStartingTire("S1"))
        state = replace(state, stops_completed=1)
        with self.assertRaisesRegex(ValueError, "not legal"):
            transition(config, state, Pit("H1"))

    def test_final_lap_stay_out_creates_terminal_state(self) -> None:
        config = sample_config(race_laps=1)
        state = create_initial_state(config, SelectStartingTire("S1"))
        result = transition(config, state, StayOut())
        self.assertEqual(result.next_state.lap, 2)
        self.assertEqual(result.next_state.current_tire_age, 1)
        self.assertEqual(legal_race_actions(config, result.next_state), ())

    def test_pit_on_final_lap_and_transition_after_finish_are_rejected(self) -> None:
        config = sample_config(race_laps=1)
        state = create_initial_state(config, SelectStartingTire("S1"))
        with self.assertRaisesRegex(ValueError, "not legal"):
            transition(config, state, Pit("H1"))
        terminal = transition(config, state, StayOut()).next_state
        with self.assertRaisesRegex(ValueError, "not legal"):
            transition(config, terminal, StayOut())


if __name__ == "__main__":
    unittest.main()
