import unittest
from dataclasses import replace

from full_race.models import DriverPaceMode, RaceRules, standard_pace_mode_models
from full_race.pit_windows import (
    PitWindowThresholds,
    calculate_family_pit_windows,
    calculate_plan_pit_windows,
    format_pit_windows,
)
from full_race.plan import recover_best_family_plans
from tests.test_full_race_solver import forced_two_stop_config, tied_three_lap_config


class PitWindowTests(unittest.TestCase):
    def test_thresholds_are_ordered_and_non_negative(self) -> None:
        for thresholds in (
            (-0.1, 1.0),
            (1.0, 0.25),
            (float("inf"), float("inf")),
        ):
            with self.subTest(thresholds=thresholds):
                with self.assertRaises(ValueError):
                    PitWindowThresholds(*thresholds)

    def test_equal_candidate_laps_form_a_contiguous_window(self) -> None:
        config = tied_three_lap_config()
        family = recover_best_family_plans(config, k=1)
        result = calculate_plan_pit_windows(config, family.plans[0].plan)
        stop = result.stops[0]

        self.assertEqual(stop.reference_lap, 2)
        self.assertEqual(stop.optimal_lap, 2)
        self.assertEqual(stop.narrow_laps, (1, 2))
        self.assertEqual(stop.broad_laps, (1, 2))
        self.assertTrue(all(item.time_delta_to_best == 0.0 for item in stop.evaluations))

    def test_two_stop_windows_hold_the_other_stop_fixed(self) -> None:
        config = forced_two_stop_config()
        family = recover_best_family_plans(config, k=1)
        reference = family.plans[0].plan
        result = calculate_plan_pit_windows(config, reference)

        self.assertEqual(len(result.stops), 2)
        for stop_index, window in enumerate(result.stops):
            other_index = 1 - stop_index
            expected_other_lap = reference.pit_laps[other_index]
            for evaluation in window.evaluations:
                self.assertEqual(
                    evaluation.plan.pit_laps[other_index],
                    expected_other_lap,
                )
                self.assertEqual(
                    evaluation.plan.compound_sequence,
                    reference.compound_sequence,
                )

    def test_modes_are_reoptimized_for_each_forced_schedule(self) -> None:
        config = replace(
            tied_three_lap_config(),
            race_laps=5,
            pace_mode_models=standard_pace_mode_models(),
            rules=RaceRules(minimum_distinct_dry_compounds=2, maximum_stops=1),
        )
        family = recover_best_family_plans(config, k=1)
        result = calculate_plan_pit_windows(config, family.plans[0].plan)

        for evaluation in result.stops[0].evaluations:
            pit_action = evaluation.plan.laps[evaluation.candidate_lap - 1].action
            self.assertEqual(pit_action.mode, DriverPaceMode.PUSH)

    def test_family_report_and_formatter_include_thresholds(self) -> None:
        config = tied_three_lap_config()
        families = recover_best_family_plans(config, k=2)
        collection = calculate_family_pit_windows(config, families)
        output = format_pit_windows(collection)

        self.assertEqual(len(collection.strategies), 2)
        self.assertIn("PACE-BASED PIT WINDOWS", output)
        self.assertIn("Narrow <= 0.25 s", output)
        self.assertIn("Broad  <= 1.00 s", output)
        self.assertIn("not tactical restrictions", output)


if __name__ == "__main__":
    unittest.main()
