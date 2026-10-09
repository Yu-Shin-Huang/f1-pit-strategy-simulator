import unittest
from dataclasses import replace

from full_race.controllers import FixedPlanController, PlanDeviationError
from full_race.environment import FullRaceEnvironment
from full_race.models import SelectStartingTire
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from tests.test_full_race_solver import tied_three_lap_config


class FixedPlanControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = tied_three_lap_config()
        optimizer = FullRaceOptimizer(self.config)
        self.plan = recover_all_plans(optimizer).best_plan
        self.controller = FixedPlanController(self.plan)
        self.environment = FullRaceEnvironment(self.config)
        self.observation = self.environment.reset(
            self.controller.starting_tire_action()
        )

    def test_controller_selects_planned_starting_set_and_lap_action(self) -> None:
        self.assertEqual(
            self.controller.starting_tire_action(),
            SelectStartingTire(self.plan.starting_tire_set_id),
        )
        self.assertEqual(
            self.controller.choose_action(self.observation),
            self.plan.laps[0].action,
        )

    def test_wrong_lap_is_rejected(self) -> None:
        wrong_public = replace(self.observation.public, lap=99)
        with self.assertRaisesRegex(PlanDeviationError, "no action"):
            self.controller.choose_action(
                replace(self.observation, public=wrong_public)
            )

    def test_wrong_tire_set_and_age_are_rejected(self) -> None:
        with self.assertRaisesRegex(PlanDeviationError, "tire set"):
            self.controller.choose_action(
                replace(self.observation, current_tire_set_id="WRONG")
            )
        with self.assertRaisesRegex(PlanDeviationError, "tire age"):
            self.controller.choose_action(
                replace(self.observation, physical_tire_age=10)
            )

    def test_planned_action_must_still_be_legal(self) -> None:
        with self.assertRaisesRegex(PlanDeviationError, "no longer legal"):
            self.controller.choose_action(
                replace(self.observation, legal_actions=())
            )


if __name__ == "__main__":
    unittest.main()
