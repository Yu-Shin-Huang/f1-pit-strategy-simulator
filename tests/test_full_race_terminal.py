import math
import unittest
from dataclasses import replace

from full_race.models import (
    Pit,
    SelectStartingTire,
    StayOut,
    TireSet,
    create_initial_state,
)
from full_race.terminal import (
    is_terminal,
    terminal_future_cost,
    validate_state_consistency,
)
from full_race.transitions import transition
from models import TireCompound
from tests.test_full_race_models import sample_config


class TerminalLegalityTests(unittest.TestCase):
    def test_only_lap_after_race_distance_is_terminal(self) -> None:
        config = sample_config(race_laps=1)
        state = create_initial_state(config, SelectStartingTire("S1"))
        self.assertFalse(is_terminal(config, state))
        terminal = transition(config, state, StayOut()).next_state
        self.assertTrue(is_terminal(config, terminal))

    def test_legal_finish_has_zero_future_cost(self) -> None:
        config = sample_config(race_laps=2)
        state = create_initial_state(config, SelectStartingTire("S1"))
        state = transition(config, state, Pit("H1")).next_state
        terminal = transition(config, state, StayOut()).next_state
        self.assertEqual(terminal_future_cost(config, terminal), 0.0)

    def test_single_compound_finish_has_infinite_future_cost(self) -> None:
        config = sample_config(race_laps=1)
        state = create_initial_state(config, SelectStartingTire("S1"))
        terminal = transition(config, state, StayOut()).next_state
        self.assertTrue(math.isinf(terminal_future_cost(config, terminal)))

    def test_nonterminal_cost_and_state_beyond_finish_are_rejected(self) -> None:
        config = sample_config(race_laps=2)
        state = create_initial_state(config, SelectStartingTire("S1"))
        with self.assertRaisesRegex(ValueError, "terminal state"):
            terminal_future_cost(config, state)
        with self.assertRaisesRegex(ValueError, "beyond"):
            is_terminal(config, replace(state, lap=4))


class StateConsistencyTests(unittest.TestCase):
    def test_valid_state_and_empty_remaining_inventory_are_allowed(self) -> None:
        config = sample_config(
            race_laps=2,
            tire_sets=(
                TireSet("S1", TireCompound.SOFT),
                TireSet("H1", TireCompound.HARD),
            ),
        )
        state = create_initial_state(config, SelectStartingTire("S1"))
        state = transition(config, state, Pit("H1")).next_state
        self.assertEqual(state.remaining_tires.sets, ())
        validate_state_consistency(config, state)

    def test_unknown_current_tire_is_rejected(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        unknown = TireSet("X1", TireCompound.SOFT)
        with self.assertRaisesRegex(ValueError, "current tire"):
            validate_state_consistency(config, replace(state, current_tire=unknown))

    def test_inconsistent_stop_count_and_compounds_are_rejected(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        with self.assertRaisesRegex(ValueError, "stop count"):
            validate_state_consistency(config, replace(state, stops_completed=1))
        with self.assertRaisesRegex(ValueError, "compounds used"):
            validate_state_consistency(
                config,
                replace(
                    state,
                    compounds_used=frozenset(
                        {TireCompound.SOFT, TireCompound.HARD}
                    ),
                ),
            )

    def test_impossible_age_and_warmup_are_rejected(self) -> None:
        config = sample_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        with self.assertRaisesRegex(ValueError, "age"):
            validate_state_consistency(config, replace(state, current_tire_age=2))
        with self.assertRaisesRegex(ValueError, "warm-up"):
            validate_state_consistency(config, replace(state, warmup_step=2))


if __name__ == "__main__":
    unittest.main()
