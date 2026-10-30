import unittest
from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters,
    DriverPaceMode,
    standard_pace_mode_models,
)
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import (
    recover_all_plans,
    recover_best_family_plans,
    recover_k_best_plans,
)
from full_race.plan_execution import (
    PlanExecutionError,
    execute_plan_comparison_in_environment,
    execute_plan_in_environment,
    format_phase_three_completion,
    format_phase_two_completion,
    validate_phase_three_completion,
    validate_phase_two_completion,
)
from full_race.scenarios import SINGAPORE_2019_FULL_RACE
from tests.test_full_race_solver import forced_two_stop_config, tied_three_lap_config


class PlanEnvironmentExecutionTests(unittest.TestCase):
    def test_phase_three_completion_gate_runs_mixed_controllers(self) -> None:
        report = validate_phase_three_completion(tied_three_lap_config())

        self.assertTrue(report.passed)
        self.assertEqual(report.cars_finished, 3)
        self.assertEqual(report.legal_finishes, 3)
        self.assertEqual(report.controller_types, 3)
        self.assertEqual(report.race_decisions_logged, 9)
        self.assertEqual(report.fixed_plan_actions_checked, 3)
        self.assertEqual(report.reactive_actions_checked, 3)
        self.assertEqual(report.game_actions_checked, 3)
        self.assertGreater(report.game_trees_evaluated, 0)
        self.assertEqual(report.unique_final_positions, 3)
        self.assertTrue(all(laps for _, laps in report.pit_histories))
        self.assertLessEqual(report.fixed_plan_time_difference, 1e-9)
        self.assertEqual(report.deterministic_replays, 1)
        self.assertIn(
            "PHASE 3 COMPLETION GATE: PASS",
            format_phase_three_completion(report),
        )

    def test_phase_two_completion_gate_passes_all_plan_categories(self) -> None:
        report = validate_phase_two_completion(tied_three_lap_config(), exact_k=3)

        self.assertTrue(report.passed)
        self.assertEqual(report.conditional_plans_returned, 3)
        self.assertGreater(report.exact_plans_returned, 0)
        self.assertEqual(report.family_plans_returned, 6)
        self.assertGreater(report.pit_window_plans_returned, 0)
        self.assertGreater(report.illegal_actions_checked, 0)
        self.assertEqual(
            report.post_finish_rejections_checked,
            report.unique_plans_executed,
        )
        self.assertLessEqual(report.maximum_time_difference, 1e-9)
        self.assertIn(
            "PHASE 2 COMPLETION GATE: PASS",
            format_phase_two_completion(report),
        )

    def test_all_three_small_race_plans_execute_exactly(self) -> None:
        config = tied_three_lap_config()
        comparison = recover_all_plans(FullRaceOptimizer(config))
        result = execute_plan_comparison_in_environment(config, comparison)
        self.assertTrue(result.matches)
        self.assertEqual(len(result.plans), 3)
        self.assertTrue(all(check.laps_checked == 3 for check in result.plans))
        self.assertTrue(
            all(abs(check.time_difference) < 1e-9 for check in result.plans)
        )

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

    def test_bellman_two_stop_plans_execute_exactly(self) -> None:
        config = forced_two_stop_config()
        comparison = recover_all_plans(FullRaceOptimizer(config))
        self.assertEqual(len(comparison.plans), 3)
        self.assertTrue(all(plan.stop_count == 2 for plan in comparison.plans))
        self.assertTrue(
            all(len(plan.compounds_used) == 3 for plan in comparison.plans)
        )

        result = execute_plan_comparison_in_environment(config, comparison)
        self.assertTrue(result.matches)
        self.assertTrue(all(check.laps_checked == 6 for check in result.plans))
        self.assertTrue(
            all(abs(check.time_difference) < 1e-9 for check in result.plans)
        )
        self.assertTrue(
            all(
                check.environment_result.final_state.stops_completed == 2
                for check in result.plans
            )
        )

    def test_non_neutral_plan_executes_with_its_own_profile(self) -> None:
        config = forced_two_stop_config()
        performance = CarPerformanceParameters(
            clean_air_pace_offset=-0.1,
            degradation_multiplier=1.15,
            warmup_multiplier=0.8,
        )
        optimizer = FullRaceOptimizer(config, performance)
        plan = recover_all_plans(optimizer).best_plan

        result = execute_plan_in_environment(config, plan)

        self.assertTrue(result.matches)
        self.assertEqual(plan.car_performance, performance)
        self.assertAlmostEqual(
            plan.time_summary.car_pace_offset,
            config.race_laps * -0.1,
        )

    def test_mismatched_execution_profile_is_rejected(self) -> None:
        config = tied_three_lap_config()
        performance = CarPerformanceParameters(clean_air_pace_offset=-0.1)
        plan = recover_all_plans(
            FullRaceOptimizer(config, performance)
        ).best_plan
        with self.assertRaisesRegex(PlanExecutionError, "differs"):
            execute_plan_in_environment(
                config,
                plan,
                CarPerformanceParameters(clean_air_pace_offset=0.1),
            )

    def test_mode_optimized_plan_executes_with_exact_wear_states(self) -> None:
        config = replace(
            tied_three_lap_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        plan = recover_all_plans(FullRaceOptimizer(config)).best_plan
        self.assertTrue(
            all(lap.action.mode is DriverPaceMode.PUSH for lap in plan.laps)
        )

        result = execute_plan_in_environment(config, plan)

        self.assertTrue(result.matches)
        self.assertEqual(
            tuple(
                record.effective_wear_units_at_start
                for record in result.environment_result.lap_history
            ),
            tuple(lap.effective_wear_units_at_start for lap in plan.laps),
        )

    def test_every_returned_k_best_plan_executes_exactly(self) -> None:
        config = tied_three_lap_config()
        alternatives = recover_k_best_plans(config, k=5)
        for ranked in alternatives.global_plans:
            with self.subTest(rank=ranked.rank):
                self.assertTrue(
                    execute_plan_in_environment(config, ranked.plan).matches
                )

    def test_every_returned_family_plan_executes_exactly(self) -> None:
        config = tied_three_lap_config()
        families = recover_best_family_plans(config, k=12)
        for ranked in families.plans:
            with self.subTest(family=ranked.family):
                self.assertTrue(
                    execute_plan_in_environment(config, ranked.plan).matches
                )


if __name__ == "__main__":
    unittest.main()
