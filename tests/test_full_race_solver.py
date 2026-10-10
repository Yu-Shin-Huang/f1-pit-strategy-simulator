import math
import unittest
from dataclasses import replace

from full_race.models import (
    CompoundModel,
    FullRaceConfig,
    Pit,
    RaceRules,
    SelectStartingTire,
    StayOut,
    TireSet,
    create_initial_state,
)
from full_race.solver import FullRaceStrategySolver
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

        lap_two = replace(initial, lap=2, current_tire_age=1)
        second = solver.solve_state(lap_two)
        self.assertEqual(second.best_action, Pit("H1"))

    def test_illegal_finish_propagates_infinity(self) -> None:
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("S1"))
        final_lap = replace(state, lap=3, current_tire_age=2)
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


if __name__ == "__main__":
    unittest.main()
