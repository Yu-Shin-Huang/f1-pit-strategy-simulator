import unittest
from dataclasses import replace

from full_race.models import CompoundModel, Pit, RaceRules, StayOut
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import (
    enumerate_compound_families,
    format_family_plans,
    format_k_best_plans,
    format_plan_comparison,
    recover_all_plans,
    recover_best_family_plans,
    recover_k_best_plans,
)
from models import TireCompound
from tests.test_full_race_solver import tied_three_lap_config


class PlanRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.optimizer = FullRaceOptimizer(tied_three_lap_config())
        self.optimization = self.optimizer.optimize_starting_tire()
        self.comparison = recover_all_plans(self.optimizer, self.optimization)

    def test_all_three_conditional_starting_plans_are_recovered(self) -> None:
        self.assertEqual(len(self.comparison.plans), 3)
        self.assertEqual(
            {plan.starting_compound for plan in self.comparison.plans},
            set(TireCompound),
        )

    def test_equal_plans_preserve_canonical_starting_order(self) -> None:
        self.assertEqual(
            tuple(plan.starting_tire_set_id for plan in self.comparison.plans),
            ("H1", "M1", "S1"),
        )
        self.assertEqual(self.comparison.best_plan.starting_tire_set_id, "H1")

    def test_exact_policy_and_pit_convention_are_recovered(self) -> None:
        plan = self.comparison.best_plan
        self.assertEqual(len(plan.laps), 3)
        self.assertEqual(plan.laps[0].action, StayOut())
        self.assertEqual(plan.laps[1].action, Pit("M1"))
        self.assertEqual(plan.laps[1].tire_set_id, "H1")
        self.assertEqual(plan.laps[2].tire_set_id, "M1")
        self.assertEqual(plan.pit_laps, (2,))
        self.assertEqual(plan.pit_stops[0].new_tire_starts_on_lap, 3)

    def test_stint_boundaries_and_tire_ages_are_correct(self) -> None:
        first, second = self.comparison.best_plan.stints
        self.assertEqual(
            (first.start_lap, first.end_lap, first.laps_completed), (1, 2, 2)
        )
        self.assertEqual((first.initial_tire_age, first.final_tire_age), (0, 2))
        self.assertEqual(
            (second.start_lap, second.end_lap, second.laps_completed), (3, 3, 1)
        )
        self.assertEqual((second.initial_tire_age, second.final_tire_age), (0, 1))

    def test_time_breakdown_matches_bellman_value(self) -> None:
        plan = self.comparison.best_plan
        self.assertEqual(plan.predicted_total_time, 305.0)
        self.assertEqual(plan.time_summary.track_base_time, 300.0)
        self.assertEqual(plan.time_summary.pit_loss, 5.0)
        self.assertEqual(plan.time_summary.total_time, plan.predicted_total_time)
        self.assertEqual(plan.laps[-1].cumulative_time, plan.predicted_total_time)

    def test_starting_warmup_is_waived_and_pitted_tire_warms_up(self) -> None:
        config = tied_three_lap_config()
        models = tuple(
            CompoundModel(
                model.compound,
                model.pace_offset,
                model.alpha,
                model.beta,
                (1.0,),
            )
            for model in config.compound_models
        )
        optimizer = FullRaceOptimizer(replace(config, compound_models=models))
        comparison = recover_all_plans(optimizer)
        for plan in comparison.plans:
            self.assertEqual(plan.laps[0].time_breakdown.warmup_loss, 0.0)
            self.assertEqual(plan.stints[1].warmup_loss, 1.0)

    def test_recovery_is_deterministic_and_does_not_mutate_inputs(self) -> None:
        config_snapshot = self.optimizer.config
        optimization_snapshot = self.optimization
        second = recover_all_plans(self.optimizer, self.optimization)
        self.assertEqual(second, self.comparison)
        self.assertEqual(self.optimizer.config, config_snapshot)
        self.assertEqual(self.optimization, optimization_snapshot)

    def test_formatter_contains_comparison_strategy_and_timing(self) -> None:
        output = format_plan_comparison(self.comparison)
        self.assertIn("FULL-RACE STARTING STRATEGY COMPARISON", output)
        self.assertIn("Start Hard (H1)", output)
        self.assertIn("Strategy: Hard -> Medium", output)
        self.assertIn("Pit lap 2", output)
        self.assertIn("new tire starts lap 3", output)
        self.assertIn("Time breakdown", output)
        self.assertIn("Total:            305.000 s", output)


class KBestPlanRecoveryTests(unittest.TestCase):
    def test_rank_one_matches_existing_global_best(self) -> None:
        config = tied_three_lap_config()
        existing = recover_all_plans(FullRaceOptimizer(config)).best_plan
        alternatives = recover_k_best_plans(config, k=5)
        first = alternatives.global_plans[0]
        self.assertEqual(first.plan, existing)
        self.assertEqual(first.time_delta_to_best, 0.0)

    def test_conditional_and_global_rankings_preserve_exact_paths(self) -> None:
        alternatives = recover_k_best_plans(tied_three_lap_config(), k=5)
        self.assertEqual(len(alternatives.plans_by_starting_tire), 3)
        self.assertEqual(len(alternatives.global_plans), 5)
        exact_keys = {
            (
                ranked.plan.starting_tire_set_id,
                tuple(lap.action for lap in ranked.plan.laps),
            )
            for ranked in alternatives.global_plans
        }
        self.assertEqual(len(exact_keys), len(alternatives.global_plans))
        self.assertEqual(
            tuple(ranked.rank for ranked in alternatives.global_plans),
            (1, 2, 3, 4, 5),
        )

    def test_formatter_separates_exact_plans_and_families(self) -> None:
        alternatives = recover_k_best_plans(tied_three_lap_config(), k=3)
        output = format_k_best_plans(alternatives)
        self.assertIn("TOP 3 EXACT STRATEGIES", output)
        self.assertIn("STRATEGY FAMILIES", output)
        self.assertIn("candidate combinations", output)


class CompoundFamilyPlanTests(unittest.TestCase):
    def family_config(self):
        return replace(
            tied_three_lap_config(),
            rules=RaceRules(
                minimum_distinct_dry_compounds=2,
                maximum_stops=2,
            ),
        )

    def test_phase_one_inventory_has_twelve_distinct_families(self) -> None:
        families = enumerate_compound_families(self.family_config())
        self.assertEqual(len(families), 12)
        self.assertEqual(len(set(families)), 12)
        self.assertEqual({len(family) for family in families}, {2, 3})

    def test_only_one_optimal_plan_is_returned_per_family(self) -> None:
        collection = recover_best_family_plans(tied_three_lap_config(), k=5)
        self.assertEqual(len(collection.plans), 5)
        self.assertEqual(
            len({ranked.family for ranked in collection.plans}),
            len(collection.plans),
        )
        self.assertTrue(
            all(ranked.plan.compound_sequence == ranked.family for ranked in collection.plans)
        )

    def test_family_formatter_reports_best_plan_not_exact_duplicates(self) -> None:
        collection = recover_best_family_plans(self.family_config(), k=3)
        output = format_family_plans(collection)
        self.assertIn("TOP 3 STRATEGY FAMILIES", output)
        self.assertIn("Best pit laps", output)
        self.assertIn("Families evaluated: 12", output)


if __name__ == "__main__":
    unittest.main()
