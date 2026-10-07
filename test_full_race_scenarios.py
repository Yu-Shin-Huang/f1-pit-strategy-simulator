import unittest

from full_race_optimizer import FullRaceOptimizer
from full_race_plan import format_plan_comparison, recover_all_plans
from full_race_scenarios import SINGAPORE_2019_FULL_RACE
from models import TireCompound


class SingaporeFullRaceScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.optimizer = FullRaceOptimizer(SINGAPORE_2019_FULL_RACE.config)
        cls.comparison = recover_all_plans(cls.optimizer)

    def test_uses_historical_race_distance_and_one_new_set_per_compound(self) -> None:
        config = SINGAPORE_2019_FULL_RACE.config
        self.assertEqual(config.race_laps, 61)
        self.assertEqual(len(config.available_inventory.sets), 3)
        self.assertTrue(all(tire.is_new for tire in config.available_inventory.sets))

    def test_unconstrained_best_family_is_hard_to_medium(self) -> None:
        plan = self.comparison.best_plan
        self.assertEqual(
            plan.compound_sequence,
            (TireCompound.HARD, TireCompound.MEDIUM),
        )
        self.assertEqual(plan.pit_laps, (36,))

    def test_soft_start_matches_historical_family_near_observed_window(self) -> None:
        plan = next(
            plan
            for plan in self.comparison.plans
            if plan.starting_compound is TireCompound.SOFT
        )
        self.assertEqual(
            plan.compound_sequence,
            (TireCompound.SOFT, TireCompound.HARD),
        )
        self.assertEqual(plan.pit_laps, (18,))
        self.assertIn("Soft to Hard", SINGAPORE_2019_FULL_RACE.historical_strategy)

    def test_full_distance_uses_bellman_not_exhaustive_search(self) -> None:
        self.assertGreater(self.optimizer.solver.evaluated_states, 0)
        self.assertGreater(self.optimizer.solver.cache_hits, 0)
        self.assertEqual(len(self.comparison.best_plan.laps), 61)

    def test_summary_output_can_omit_lap_by_lap_policy(self) -> None:
        output = format_plan_comparison(
            self.comparison,
            include_lap_by_lap=False,
        )
        self.assertIn("Strategy: Hard -> Medium", output)
        self.assertNotIn("Lap-by-lap policy", output)


if __name__ == "__main__":
    unittest.main()
