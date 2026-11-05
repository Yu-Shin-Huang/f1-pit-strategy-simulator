import unittest

from full_race.race_control_validation import (
    format_phase_four_validation,
    validate_phase_four_scenarios,
)


class PhaseFourValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = validate_phase_four_scenarios()

    def test_all_five_fixed_scenarios_pass(self):
        self.assertEqual(
            tuple(scenario.name for scenario in self.report.scenarios),
            (
                "Green baseline", "Early VSC", "Pit-window VSC",
                "Early Safety Car", "Late Safety Car",
            ),
        )

    def test_report_exposes_events_decisions_and_completion_gate(self):
        rendered = format_phase_four_validation(self.report)
        self.assertIn("Early VSC: PASS", rendered)
        self.assertIn("Late Safety Car: PASS", rendered)
        self.assertIn("RESTART", rendered)
        self.assertIn("Seeded Markov replay: PASS", rendered)
        self.assertIn("Completion gate: PASS (5 deterministic scenarios)", rendered)

    def test_early_safety_car_follows_independent_minimum_time(self):
        scenario = next(
            item for item in self.report.scenarios
            if item.name == "Early Safety Car"
        )
        pits = tuple(
            record.lap
            for record in scenario.result.environment_result.for_car("first").lap_history
            if record.pit_loss > 0
        )
        self.assertEqual(pits[0], 13)


if __name__ == "__main__":
    unittest.main()
