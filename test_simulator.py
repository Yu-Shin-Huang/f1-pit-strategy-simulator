import unittest

from models import RaceParameters, RaceState
from physics import finish_payoff, lap_time, remaining_time
from scenarios import get_scenario
from solver import StrategySolver


class PhysicsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.parameters = RaceParameters()

    def test_lap_time_uses_linear_and_quadratic_degradation(self) -> None:
        self.assertAlmostEqual(lap_time(10, self.parameters), 90.7)

    def test_pit_lap_and_new_tire_age(self) -> None:
        result = remaining_time(12, 3, 0, self.parameters)
        expected = 113.5 + lap_time(0, self.parameters) + lap_time(1, self.parameters)
        self.assertAlmostEqual(result, expected)

    def test_positive_payoff_means_b_wins(self) -> None:
        self.assertEqual(finish_payoff(2.0, 100.0, 97.0), 1.0)


class SolverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.solver = StrategySolver(RaceParameters())
        self.state = RaceState(40, 10, 2.0, 18, 16)

    def test_matrix_contains_finite_values(self) -> None:
        matrix = self.solver.build_matrix(self.state)
        for value in vars(matrix).values():
            self.assertIsInstance(value, float)

    def test_a_best_response_minimizes_each_column(self) -> None:
        matrix = self.solver.build_matrix(self.state)
        decision = self.solver.solve_matrix(matrix)
        if decision.b_action == "Pit":
            self.assertEqual(decision.payoff, min(matrix.mutual_pit, matrix.undercut))
        else:
            self.assertEqual(decision.payoff, min(matrix.overcut, matrix.both_stay))

    def test_simulation_returns_valid_laps(self) -> None:
        result = self.solver.run(self.state, verbose=False)
        self.assertGreaterEqual(result.trigger_lap, self.state.current_lap)
        self.assertLess(result.trigger_lap, self.state.current_lap + self.state.laps_remaining)
        self.assertGreaterEqual(result.a_counter_lap, result.trigger_lap)

    def test_state_can_advance_when_b_moves_ahead(self) -> None:
        close_state = RaceState(10, 2, 0.01, 30, 0)
        advanced = close_state.advance_one_lap(92.0, 90.0)
        self.assertLess(advanced.gap, 0)


class ScenarioTests(unittest.TestCase):
    def test_singapore_2019_preset(self) -> None:
        scenario = get_scenario("singapore-2019")
        self.assertEqual(scenario.state.current_lap, 19)
        self.assertEqual(scenario.state.laps_remaining, 43)
        self.assertAlmostEqual(scenario.state.gap, 3.502)


if __name__ == "__main__":
    unittest.main()
