import unittest

from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.plan_execution import (
    execute_plan_comparison_in_environment,
    execute_plan_in_environment,
)
from full_race.scenarios import SINGAPORE_2019_FULL_RACE
from tests.test_full_race_solver import tied_three_lap_config


class PlanEnvironmentExecutionTests(unittest.TestCase):
    def test_all_three_small_race_plans_execute_exactly(self) -> None:
        config = tied_three_lap_config()
        comparison = recover_all_plans(FullRaceOptimizer(config))
        result = execute_plan_comparison_in_environment(config, comparison)
        self.assertTrue(result.matches)
        self.assertEqual(len(result.plans), 3)
        self.assertTrue(all(check.laps_checked == 3 for check in result.plans))
        self.assertTrue(all(check.time_difference == 0.0 for check in result.plans))

    def test_execution_is_deterministic_and_does_not_mutate_plan(self) -> None:
        config = tied_three_lap_config()
        plan = recover_all_plans(FullRaceOptimizer(config)).best_plan
        snapshot = plan
        first = execute_plan_in_environment(config, plan)
        second = execute_plan_in_environment(config, plan)
        self.assertEqual(first, second)
        self.assertEqual(plan, snapshot)

    def test_singapore_full_distance_plans_execute_exactly(self) -> None:
        config = SINGAPORE_2019_FULL_RACE.config
        comparison = recover_all_plans(FullRaceOptimizer(config))
        result = execute_plan_comparison_in_environment(config, comparison)
        self.assertTrue(result.matches)
        self.assertEqual(len(result.plans), 3)
        self.assertTrue(all(check.laps_checked == 61 for check in result.plans))
        self.assertTrue(
            all(abs(check.time_difference) < 1e-9 for check in result.plans)
        )


if __name__ == "__main__":
    unittest.main()
