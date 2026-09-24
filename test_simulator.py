import unittest

from models import RaceParameters, RaceState, TireCompound
from physics import finish_payoff, lap_time, remaining_time
from scenarios import get_scenario
from solver import StrategySolver


class PhysicsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parameters = RaceParameters()

    def test_compounds_have_distinct_curves(self) -> None:
        soft = lap_time(20, self.parameters, TireCompound.SOFT)
        hard = lap_time(20, self.parameters, TireCompound.HARD)
        self.assertNotEqual(soft, hard)

    def test_pit_changes_to_selected_compound(self) -> None:
        result = remaining_time(
            12, TireCompound.SOFT, 3, 0, TireCompound.HARD, self.parameters
        )
        hard = self.parameters.hard
        expected = (
            hard.base_time + self.parameters.pit_loss + hard.warmup_penalty
            + lap_time(0, self.parameters, TireCompound.HARD)
            + lap_time(1, self.parameters, TireCompound.HARD)
        )
        self.assertAlmostEqual(result, expected)

    def test_positive_payoff_means_b_wins(self) -> None:
        self.assertEqual(finish_payoff(2.0, 100.0, 97.0), 1.0)


class SolverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.solver = StrategySolver(RaceParameters())
        self.state = RaceState(40, 10, 2.0, 18, 16)

    def test_matrix_is_three_by_three(self) -> None:
        matrix = self.solver.build_matrix(self.state)
        self.assertEqual(len(matrix.actions_a), 3)
        self.assertEqual(len(matrix.actions_b), 3)
        self.assertEqual(len(matrix.cells), 9)

    def test_second_car_maximizes_selected_first_car_row(self) -> None:
        matrix = self.solver.build_matrix(self.state)
        decision = self.solver.solve_matrix(matrix)
        expected = max(
            matrix.outcome(decision.first_car_action, action_b).payoff
            for action_b in matrix.actions_b
        )
        self.assertEqual(decision.outcome.payoff, expected)

    def test_first_car_minimizes_second_cars_best_response(self) -> None:
        matrix = self.solver.build_matrix(self.state)
        decision = self.solver.solve_matrix(matrix)
        row_values = [
            max(matrix.outcome(action_a, action_b).payoff for action_b in matrix.actions_b)
            for action_a in matrix.actions_a
        ]
        self.assertEqual(decision.outcome.payoff, min(row_values))

    def test_simulation_returns_compound_choices(self) -> None:
        result = self.solver.run(self.state, verbose=False)
        self.assertIn(
            result.second_car_compound, (TireCompound.MEDIUM, TireCompound.HARD)
        )
        self.assertIn(
            result.first_car_compound, (TireCompound.MEDIUM, TireCompound.HARD)
        )

    def test_state_can_advance_when_b_moves_ahead(self) -> None:
        close_state = RaceState(10, 2, 0.01, 30, 0)
        advanced = close_state.advance_one_lap(92.0, 90.0)
        self.assertLess(advanced.gap, 0)


class ScenarioTests(unittest.TestCase):
    def test_singapore_starts_on_soft_with_medium_and_hard_available(self) -> None:
        scenario = get_scenario("singapore-2019")
        self.assertEqual(scenario.state.current_lap, 19)
        self.assertEqual(scenario.state.compound_a, TireCompound.SOFT)
        self.assertEqual(
            scenario.parameters.available_pit_compounds,
            (TireCompound.MEDIUM, TireCompound.HARD),
        )

    def test_singapore_uses_first_car_then_second_car_order(self) -> None:
        scenario = get_scenario("singapore-2019")
        solver = StrategySolver(scenario.parameters)
        decision = solver.solve_matrix(solver.build_matrix(scenario.state))
        self.assertEqual(decision.first_car_action.compound, TireCompound.HARD)
        self.assertEqual(decision.second_car_response.compound, TireCompound.HARD)


if __name__ == "__main__":
    unittest.main()
