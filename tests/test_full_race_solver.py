import math
import unittest
from dataclasses import replace

from full_race.models import (
    CompoundModel,
    DriverPaceMode,
    FullRaceConfig,
    Pit,
    RaceRules,
    SelectStartingTire,
    StayOut,
    TireSet,
    create_initial_state,
    standard_pace_mode_models,
)
from full_race.solver import FullRaceStrategySolver, KBestStrategySolver
from full_race.transitions import transition
from models import TireCompound


def tied_three_lap_config() -> FullRaceConfig:
    return FullRaceConfig(
        race_name="Bellman Test",
        race_laps=3,
        track_base_time=100.0,
        pit_loss=5.0,
        lap_1_fuel_time_loss=0.0,
        compound_models=tuple(
            CompoundModel(compound, 0.0, 0.0, 0.0)
            for compound in TireCompound
        ),
        tire_sets=(
            TireSet("S1", TireCompound.SOFT),
            TireSet("H1", TireCompound.HARD),
            TireSet("M1", TireCompound.MEDIUM),
        ),
        rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=1),
    )


def forced_two_stop_config() -> FullRaceConfig:
    """Small race where a legal finish requires all three dry compounds."""
    return FullRaceConfig(
        race_name="Two-Stop Environment Test",
        race_laps=6,
        track_base_time=100.0,
        pit_loss=5.0,
        lap_1_fuel_time_loss=0.0,
        compound_models=(
            CompoundModel(TireCompound.SOFT, 0.0, 0.0, 0.0, (0.2,)),
            CompoundModel(TireCompound.MEDIUM, 0.0, 0.0, 0.0, (0.4, 0.1)),
            CompoundModel(TireCompound.HARD, 0.0, 0.0, 0.0, (0.6,)),
        ),
        tire_sets=(
            TireSet("S1", TireCompound.SOFT),
            TireSet("M1", TireCompound.MEDIUM),
            TireSet("H1", TireCompound.HARD),
        ),
        rules=RaceRules(minimum_distinct_dry_compounds=3, maximum_stops=2),
    )


class BellmanSolverTests(unittest.TestCase):
    def test_solver_finds_minimum_legal_time(self) -> None:
        config = tied_three_lap_config()
        initial = create_initial_state(config, SelectStartingTire("S1"))
        result = FullRaceStrategySolver(config).solve_state(initial)
        self.assertEqual(result.remaining_time, 305.0)

    def test_deterministic_tie_break_delays_equal_cost_stop(self) -> None:
        config = tied_three_lap_config()
        solver = FullRaceStrategySolver(config)
        initial = create_initial_state(config, SelectStartingTire("S1"))
        first = solver.solve_state(initial)
        self.assertEqual(first.best_action, StayOut())

        lap_two = replace(
            initial,
            lap=2,
            current_tire_age=1,
            effective_wear_units=100,
        )
        second = solver.solve_state(lap_two)
        self.assertEqual(second.best_action, Pit("H1"))

    def test_illegal_finish_propagates_infinity(self) -> None:
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        final_lap = replace(
            state,
            lap=3,
            current_tire_age=2,
            effective_wear_units=200,
        )
        result = FullRaceStrategySolver(config).solve_state(final_lap)
        self.assertTrue(math.isinf(result.remaining_time))
        self.assertIsNone(result.best_action)

    def test_repeated_solve_uses_cache(self) -> None:
        config = tied_three_lap_config()
        solver = FullRaceStrategySolver(config)
        state = create_initial_state(config, SelectStartingTire("S1"))
        first = solver.solve_state(state)
        states_after_first = solver.evaluated_states
        hits_after_first = solver.cache_hits
        second = solver.solve_state(state)
        self.assertEqual(first, second)
        self.assertEqual(solver.evaluated_states, states_after_first)
        self.assertEqual(solver.cache_hits, hits_after_first + 1)

    def test_solver_does_not_mutate_initial_state(self) -> None:
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        snapshot = state
        FullRaceStrategySolver(config).solve_state(state)
        self.assertEqual(state, snapshot)

    def test_solver_trades_early_conservation_for_late_push(self) -> None:
        config = replace(
            tied_three_lap_config(),
            race_laps=5,
            compound_models=tuple(
                CompoundModel(compound, 0.0, 1.0, 0.0)
                for compound in TireCompound
            ),
            rules=RaceRules(
                minimum_distinct_dry_compounds=1,
                maximum_stops=0,
            ),
            pace_mode_models=standard_pace_mode_models(),
        )
        state = create_initial_state(config, SelectStartingTire("S1"))
        solver = FullRaceStrategySolver(config)
        modes = []
        while state.lap <= config.race_laps:
            result = solver.solve_state(state)
            self.assertIsNotNone(result.best_action)
            modes.append(result.best_action.mode)
            state = transition(config, state, result.best_action).next_state

        self.assertEqual(modes[0], DriverPaceMode.CONSERVE)
        self.assertEqual(modes[-1], DriverPaceMode.PUSH)


class KBestSolverTests(unittest.TestCase):
    def test_invalid_k_is_rejected(self) -> None:
        for invalid in (0, -1, 51, 1.5, True):
            with self.subTest(k=invalid):
                with self.assertRaisesRegex(ValueError, "k must"):
                    KBestStrategySolver(tied_three_lap_config(), invalid)

    def test_legal_and_illegal_terminal_base_cases(self) -> None:
        config = tied_three_lap_config()
        legal = create_initial_state(config, SelectStartingTire("S1"))
        legal = replace(
            legal,
            lap=4,
            current_tire_age=3,
            effective_wear_units=300,
            compounds_used=frozenset({TireCompound.SOFT, TireCompound.HARD}),
            stops_completed=1,
            remaining_tires=legal.remaining_tires.without("H1"),
        )
        # The fitted tire must be one of the consumed sets for consistency.
        legal = replace(legal, current_tire=config.available_inventory.get("H1"))
        illegal = replace(
            create_initial_state(config, SelectStartingTire("S1")),
            lap=4,
            current_tire_age=3,
            effective_wear_units=300,
        )
        solver = KBestStrategySolver(config, 3)
        self.assertEqual(len(solver.solve_state(legal)), 1)
        self.assertEqual(solver.solve_state(legal)[0].remaining_time, 0.0)
        self.assertEqual(solver.solve_state(illegal), ())

    def test_rank_one_matches_existing_bellman_action_path(self) -> None:
        config = tied_three_lap_config()
        initial = create_initial_state(config, SelectStartingTire("H1"))
        single = FullRaceStrategySolver(config)
        state = initial
        expected = []
        while state.lap <= config.race_laps:
            result = single.solve_state(state)
            expected.append(result.best_action)
            state = transition(config, state, result.best_action).next_state

        k_best = KBestStrategySolver(config, 5)
        candidates = k_best.solve_state(initial)
        self.assertEqual(candidates[0].remaining_time, 305.0)
        self.assertEqual(k_best.recover_actions(initial, 0), tuple(expected))

    def test_driver_mode_sequences_remain_distinct_exact_paths(self) -> None:
        config = replace(
            tied_three_lap_config(),
            race_laps=2,
            rules=RaceRules(
                minimum_distinct_dry_compounds=1,
                maximum_stops=0,
            ),
            pace_mode_models=standard_pace_mode_models(),
        )
        initial = create_initial_state(config, SelectStartingTire("H1"))
        solver = KBestStrategySolver(config, 5)
        paths = tuple(
            solver.recover_actions(initial, rank)
            for rank in range(len(solver.solve_state(initial)))
        )
        self.assertEqual(len(paths), 5)
        self.assertEqual(len(set(paths)), 5)
        self.assertGreater(
            len({tuple(action.mode for action in path) for path in paths}),
            1,
        )


if __name__ == "__main__":
    unittest.main()
