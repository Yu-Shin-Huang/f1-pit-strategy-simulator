import unittest
from dataclasses import replace

from full_race.controllers import (
    MultiCarRaceRunner,
    RaceControlAdaptiveController,
    StrategyLabel,
)
from full_race.models import (
    Pit,
    RaceControlEvent,
    RaceControlState,
    RaceControlStatus,
    SafetyCarParameters,
    SelectStartingTire,
    StayOut,
    create_initial_state,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.race_control_strategy import RaceControlContinuationSolver
from full_race.solver import FullRaceStrategySolver
from tests.test_full_race_solver import tied_three_lap_config


def hard_plan(config):
    return next(
        plan
        for plan in recover_all_plans(FullRaceOptimizer(config)).plans
        if plan.starting_tire_set_id == "H1"
    )


class RaceControlContinuationSolverTests(unittest.TestCase):
    def test_green_continuation_matches_existing_bellman_solver(self):
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("H1"))

        ordinary = FullRaceStrategySolver(config).solve_state(state)
        adaptive = RaceControlContinuationSolver(config).solve_state(
            state,
            RaceControlStatus(),
        )

        self.assertEqual(adaptive.best_action, ordinary.best_action)
        self.assertAlmostEqual(
            adaptive.expected_remaining_time,
            ordinary.remaining_time,
        )

    def test_final_vsc_reduced_loss_can_advance_stop(self):
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("H1"))
        solver = RaceControlContinuationSolver(config)

        result = solver.solve_state(
            state,
            RaceControlStatus(RaceControlState.VSC, 0, True),
        )

        self.assertIsInstance(result.best_action, Pit)
        self.assertEqual(result.best_action.set_id, "M1")
        stay = next(
            item for item in result.evaluations if isinstance(item.action, StayOut)
        )
        selected = next(
            item for item in result.evaluations if item.action == result.best_action
        )
        self.assertLess(selected.expected_total_time, stay.expected_total_time)

    def test_nonfinal_sc_includes_guaranteed_next_controlled_lap(self):
        config = tied_three_lap_config()
        state = create_initial_state(config, SelectStartingTire("H1"))
        solver = RaceControlContinuationSolver(config)

        ending = solver.solve_state(
            state,
            RaceControlStatus(RaceControlState.SAFETY_CAR, 0, True),
        )
        continuing = solver.solve_state(
            state,
            RaceControlStatus(RaceControlState.SAFETY_CAR, 0, False),
        )

        self.assertGreater(
            continuing.expected_remaining_time,
            ending.expected_remaining_time,
        )
        self.assertNotEqual(continuing.best_action, ending.best_action)

    def test_safety_car_does_not_force_a_pit_when_no_time_is_saved(self):
        config = replace(
            tied_three_lap_config(),
            safety_car_parameters=SafetyCarParameters(pit_loss_multiplier=1.0),
        )
        state = create_initial_state(config, SelectStartingTire("H1"))

        result = RaceControlContinuationSolver(config).solve_state(
            state,
            RaceControlStatus(RaceControlState.SAFETY_CAR, 0, True),
        )

        self.assertIsInstance(result.best_action, StayOut)

    def test_hidden_script_does_not_change_identical_public_decision(self):
        base = tied_three_lap_config()
        short = replace(
            base,
            race_control_events=(
                RaceControlEvent(1, RaceControlState.SAFETY_CAR, 1),
            ),
        )
        long = replace(
            base,
            race_control_events=(
                RaceControlEvent(1, RaceControlState.SAFETY_CAR, 3),
            ),
        )
        state = create_initial_state(base, SelectStartingTire("H1"))
        public = RaceControlStatus(RaceControlState.SAFETY_CAR, 0, False)

        first = RaceControlContinuationSolver(short).solve_state(state, public)
        second = RaceControlContinuationSolver(long).solve_state(state, public)

        self.assertEqual(first, second)


class RaceControlAdaptiveControllerTests(unittest.TestCase):
    def test_controller_deviates_legally_under_vsc_and_finishes(self):
        config = replace(
            tied_three_lap_config(),
            race_control_events=(
                RaceControlEvent(1, RaceControlState.VSC, 1),
            ),
        )
        plan = hard_plan(config)
        entries = tuple(
            CarEntry(
                f"car_{index}",
                f"Car {index}",
                initial_time_offset=(index - 1) * 0.2,
            )
            for index in range(1, 4)
        )
        controllers = tuple(
            RaceControlAdaptiveController(entry.car_id, config, plan)
            for entry in entries
        )
        result = MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, entries),
            controllers,
        ).run_to_finish()

        self.assertTrue(
            all(car_result.legal_finish for _, car_result in result.environment_result.cars)
        )
        for controller in controllers:
            self.assertEqual(len(controller.decision_history), config.race_laps)
            first = controller.decision_history[0]
            self.assertIsInstance(first.original_plan_action, StayOut)
            self.assertIsInstance(first.selected_action, Pit)
            self.assertTrue(first.deviated_from_plan)
        first_records = tuple(
            record for record in result.decision_log if record.lap == 1
        )
        self.assertTrue(
            all(record.strategy_label is StrategyLabel.VSC_STOP for record in first_records)
        )


if __name__ == "__main__":
    unittest.main()
