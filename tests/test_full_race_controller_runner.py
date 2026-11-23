import unittest
from unittest.mock import patch
from dataclasses import replace

from full_race.controllers import (
    ControllerConfigurationError,
    ControllerDecisionError,
    FixedPlanRaceController,
    PredictedGameOutcome,
    IllegalControllerActionError,
    MultiCarRaceRunner,
    PaceDecision,
    PlanAwareReactiveController,
    PlanDeviationError,
    PitDecision,
    RaceDecision,
    StartingTireDecision,
    StrategyLabel,
    SequentialGameTheoryController,
    RaceController,
)
from full_race.optimizer import FullRaceOptimizer
from full_race.pit_windows import calculate_plan_pit_windows
from full_race.plan import recover_all_plans
from full_race.scenarios import SINGAPORE_2019_FULL_RACE
from full_race.solver import FullRaceStrategySolver
from full_race.transitions import transition
from full_race.models import (
    CarPerformanceParameters,
    Pit,
    RaceControlEvent,
    RaceControlState,
    TrackInteractionParameters,
    SelectStartingTire,
    StayOut,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from tests.test_full_race_solver import tied_three_lap_config


class ScriptedController:
    def __init__(self, car_id, actions, start_set="H1"):
        self.car_id = car_id
        self.actions = tuple(actions)
        self.start_set = start_set
        self.start_calls = 0
        self.action_calls = 0
        self.pre_race_observations = []
        self.race_observations = []
        self.pit_observations = []

    def choose_starting_tire(self, observation):
        self.start_calls += 1
        self.pre_race_observations.append(observation)
        return StartingTireDecision(
            self.car_id,
            SelectStartingTire(self.start_set),
            "Use scripted starting tire",
        )

    def choose_action(self, observation):
        self.action_calls += 1
        self.race_observations.append(observation)
        action = self.actions[self.action_calls - 1]
        return RaceDecision(
            self.car_id,
            action,
            f"Scripted lap {observation.shared.lap}",
            StrategyLabel.PLANNED,
        )

    def choose_pace(self, observation):
        self.race_observations.append(observation)
        action = self.actions[self.action_calls]
        return PaceDecision(
            self.car_id,
            action.mode,
            f"Scripted pace lap {observation.shared.lap}",
        )

    def choose_pit(self, observation):
        self.action_calls += 1
        self.pit_observations.append(observation)
        action = self.actions[self.action_calls - 1]
        return PitDecision(
            self.car_id,
            action.set_id if isinstance(action, Pit) else None,
            f"Scripted lap {observation.race.shared.lap}",
            StrategyLabel.PLANNED,
        )


def entries():
    return (
        CarEntry("car_1", "First Car", initial_time_offset=0.0),
        CarEntry("car_2", "Second Car", initial_time_offset=0.2),
        CarEntry("car_3", "Third Car", initial_time_offset=0.4),
    )


def legal_controllers():
    actions = (StayOut(), Pit("M1"), StayOut())
    return tuple(
        ScriptedController(entry.car_id, actions) for entry in entries()
    )


class ControllerRunnerConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.environment = MultiCarRaceEnvironment(
            tied_three_lap_config(), entries()
        )

    def test_controllers_must_map_one_to_one_to_entrants(self):
        valid = legal_controllers()
        with self.assertRaisesRegex(ControllerConfigurationError, "missing"):
            MultiCarRaceRunner(self.environment, valid[:2])
        with self.assertRaisesRegex(ControllerConfigurationError, "unique"):
            MultiCarRaceRunner(
                self.environment,
                (valid[0], valid[0], valid[2]),
            )
        with self.assertRaisesRegex(ControllerConfigurationError, "unknown"):
            MultiCarRaceRunner(
                self.environment,
                (valid[0], valid[1], ScriptedController("unknown", ())),
            )

    def test_wrong_starting_decision_type_is_rejected_before_reset(self):
        class WrongStartController(ScriptedController):
            def choose_starting_tire(self, observation):
                self.start_calls += 1
                return RaceDecision(self.car_id, StayOut(), "Wrong type")

        controllers = list(legal_controllers())
        controllers[1] = WrongStartController("car_2", ())
        runner = MultiCarRaceRunner(self.environment, tuple(controllers))

        with self.assertRaisesRegex(ControllerDecisionError, "wrong starting"):
            runner.start()
        self.assertFalse(self.environment.has_started)
        self.assertTrue(all(controller.start_calls == 1 for controller in controllers))

    def test_unknown_starting_set_is_rejected_before_reset(self):
        controllers = list(legal_controllers())
        controllers[2] = ScriptedController("car_3", (), start_set="UNKNOWN")
        runner = MultiCarRaceRunner(self.environment, tuple(controllers))

        with self.assertRaises(IllegalControllerActionError):
            runner.start()
        self.assertFalse(self.environment.has_started)
        self.assertFalse(runner.decision_log[-1].legal)


class ControllerRunnerExecutionTests(unittest.TestCase):
    def setUp(self):
        self.environment = MultiCarRaceEnvironment(
            tied_three_lap_config(), entries()
        )
        self.controllers = legal_controllers()
        self.runner = MultiCarRaceRunner(self.environment, self.controllers)

    def test_track_interactions_are_identical_public_pre_race_information(self):
        parameters = TrackInteractionParameters.balanced()
        config = replace(
            tied_three_lap_config(),
            track_interactions=parameters,
        )
        controllers = legal_controllers()
        runner = MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, entries()), controllers
        )

        runner.start()

        self.assertTrue(
            all(
                controller.pre_race_observations[0].track_interactions
                == parameters
                for controller in controllers
            )
        )

    def test_controllers_receive_private_view_from_one_shared_snapshot(self):
        observation = self.runner.start()
        self.runner.step()

        self.assertEqual(observation.shared.lap, 1)
        self.assertTrue(all(controller.start_calls == 1 for controller in self.controllers))
        self.assertTrue(all(controller.action_calls == 1 for controller in self.controllers))
        seen = tuple(controller.race_observations[0] for controller in self.controllers)
        self.assertEqual({view.car_id for view in seen}, {"car_1", "car_2", "car_3"})
        self.assertTrue(all(view.shared == seen[0].shared for view in seen))
        self.assertTrue(
            all(view.own.current_tire_set_id == "H1" for view in seen)
        )

    def test_decision_log_records_public_race_control_state(self):
        config = replace(
            tied_three_lap_config(),
            race_control_events=(
                RaceControlEvent(2, RaceControlState.VSC, 1),
                RaceControlEvent(3, RaceControlState.SAFETY_CAR, 1),
            ),
        )
        runner = MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, entries()),
            legal_controllers(),
        )

        result = runner.run_to_finish()
        by_lap = {
            lap: {
                record.race_control_state
                for record in result.decision_log
                if record.lap == lap
            }
            for lap in (1, 2, 3)
        }
        self.assertEqual(by_lap[1], {RaceControlState.GREEN})
        self.assertEqual(by_lap[2], {RaceControlState.VSC})
        self.assertEqual(by_lap[3], {RaceControlState.SAFETY_CAR})
        self.assertTrue(
            all(
                record.race_control_ending_this_lap
                for record in result.decision_log
                if record.lap in (2, 3)
            )
        )

    def test_public_opponent_last_lap_time_and_pit_flag_are_visible(self):
        self.runner.start()
        self.runner.step()
        lap_two_view = self.environment.observe().for_car("car_1")
        self.assertTrue(
            all(opponent.last_lap_time == 100.0 for opponent in lap_two_view.competitors)
        )
        self.assertTrue(
            all(not opponent.last_lap_was_pit for opponent in lap_two_view.competitors)
        )

        self.runner.step()
        lap_three_view = self.environment.observe().for_car("car_1")
        self.assertTrue(
            all(opponent.last_lap_time == 105.0 for opponent in lap_three_view.competitors)
        )
        self.assertTrue(
            all(opponent.last_lap_was_pit for opponent in lap_three_view.competitors)
        )
        self.assertTrue(
            all(not hasattr(opponent, "time_breakdown") for opponent in lap_three_view.competitors)
        )

    def test_illegal_race_decision_rejects_joint_lap_without_mutation(self):
        class IllegalController(ScriptedController):
            def choose_pit(self, observation):
                self.action_calls += 1
                return PitDecision(
                    self.car_id,
                    "H1",
                    "Deliberately illegal",
                    StrategyLabel.FALLBACK,
                )

        controllers = list(legal_controllers())
        controllers[1] = IllegalController("car_2", (StayOut(),))
        runner = MultiCarRaceRunner(self.environment, tuple(controllers))
        runner.start()
        state_before = self.environment.state

        with self.assertRaises(IllegalControllerActionError):
            runner.step()

        self.assertEqual(self.environment.state, state_before)
        self.assertEqual(self.environment.history, ())
        self.assertEqual(
            tuple(controller.action_calls for controller in controllers),
            (1, 1, 0),
        )
        self.assertFalse(runner.decision_log[-1].legal)

    def test_wrong_car_decision_is_rejected(self):
        class WrongCarController(ScriptedController):
            def choose_pit(self, observation):
                self.action_calls += 1
                return PitDecision("car_1", None, "Wrong owner")

        controllers = list(legal_controllers())
        controllers[1] = WrongCarController("car_2", (StayOut(),))
        runner = MultiCarRaceRunner(self.environment, tuple(controllers))
        runner.start()

        with self.assertRaisesRegex(ControllerDecisionError, "decision for"):
            runner.step()
        self.assertEqual(self.environment.history, ())

    def test_complete_race_logs_explanations_positions_and_timing(self):
        result = self.runner.run_to_finish()

        self.assertTrue(result.environment_result.final_classification.completed_lap == 3)
        self.assertEqual(len(result.decision_log), 12)
        self.assertTrue(all(controller.start_calls == 1 for controller in self.controllers))
        self.assertTrue(all(controller.action_calls == 3 for controller in self.controllers))
        race_records = tuple(record for record in result.decision_log if record.lap)
        self.assertEqual(len(race_records), 9)
        self.assertTrue(all(record.legal for record in race_records))
        self.assertTrue(all(record.strategy_label is StrategyLabel.PLANNED for record in race_records))
        self.assertTrue(all(record.position_before is not None for record in race_records))
        self.assertTrue(all(record.position_after is not None for record in race_records))
        self.assertTrue(all(record.lap_time is not None for record in race_records))

    def test_scripted_runs_are_deterministic(self):
        first = self.runner.run_to_finish()
        second_environment = MultiCarRaceEnvironment(
            tied_three_lap_config(), entries()
        )
        second = MultiCarRaceRunner(
            second_environment,
            legal_controllers(),
        ).run_to_finish()

        self.assertEqual(first, second)


class SequentialPitDecisionTests(unittest.TestCase):
    def test_two_and_three_second_boundaries_are_pairwise(self):
        for threshold in (2.0, 3.0):
            with self.subTest(threshold=threshold):
                actions = tuple((StayOut(),) for _ in range(3))
                runner, controllers = self._runner((0., threshold-.1, threshold), actions,
                                                    reaction_time=threshold)
                runner.start()
                runner.step()
                visible = tuple(tuple(item.car_id for item in controller.pit_observations[0].earlier_decisions)
                                for controller in controllers)
                self.assertEqual(visible, ((), (), ('car_1',)))

    def test_default_reaction_time_is_two_seconds(self):
        from full_race.game_team_examples import game_team_config
        self.assertEqual(tied_three_lap_config().pit_reaction_time_seconds, 2.)
        self.assertEqual(game_team_config().pit_reaction_time_seconds, 2.)

    def _runner(self, offsets, actions, reaction_time=1.0, controllers=None):
        config = replace(
            tied_three_lap_config(),
            pit_reaction_time_seconds=reaction_time,
        )
        race_entries = tuple(
            CarEntry(f"car_{index}", f"Car {index}", initial_time_offset=offset)
            for index, offset in enumerate(offsets, start=1)
        )
        if controllers is None:
            controllers = tuple(
                ScriptedController(entry.car_id, car_actions)
                for entry, car_actions in zip(race_entries, actions)
            )
        return MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, race_entries),
            controllers,
        ), controllers

    def test_one_second_threshold_filters_each_earlier_commitment(self):
        actions = tuple((StayOut(),) for _ in range(3))
        runner, controllers = self._runner((0.0, 1.5, 1.9), actions)
        runner.start()
        runner.step()

        visible = tuple(
            tuple(item.car_id for item in controller.pit_observations[0].earlier_decisions)
            for controller in controllers
        )
        self.assertEqual(visible, ((), ("car_1",), ("car_1",)))
        public = controllers[1].pit_observations[0].earlier_decisions[0]
        self.assertFalse(hasattr(public, "destination_set_id"))

    def test_zero_threshold_produces_perfect_information_order(self):
        actions = tuple((StayOut(),) for _ in range(3))
        runner, controllers = self._runner(
            (0.0, 0.2, 0.4), actions, reaction_time=0.0
        )
        runner.start()
        runner.step()

        visible_counts = tuple(
            len(controller.pit_observations[0].earlier_decisions)
            for controller in controllers
        )
        self.assertEqual(visible_counts, (0, 1, 2))

    def test_follower_can_match_visible_leader_stop(self):
        class MatchLeaderController(ScriptedController):
            def choose_pit(self, observation):
                self.action_calls += 1
                self.pit_observations.append(observation)
                leader_pits = any(
                    decision.pits for decision in observation.earlier_decisions
                )
                return PitDecision(
                    self.car_id,
                    "M1" if leader_pits else None,
                    "Match visible leader" if leader_pits else "Stay out",
                    StrategyLabel.COVER if leader_pits else StrategyLabel.PLANNED,
                )

        race_entries = (
            CarEntry("car_1", "Car 1", initial_time_offset=0.0),
            CarEntry("car_2", "Car 2", initial_time_offset=1.2),
            CarEntry("car_3", "Car 3", initial_time_offset=2.4),
        )
        controllers = (
            ScriptedController("car_1", (Pit("M1"),)),
            MatchLeaderController("car_2", (StayOut(),)),
            ScriptedController("car_3", (StayOut(),)),
        )
        config = replace(
            tied_three_lap_config(), pit_reaction_time_seconds=1.0
        )
        runner = MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, race_entries), controllers
        )
        runner.start()
        lap = runner.step()

        self.assertIsInstance(lap.for_car("car_1").record.action, Pit)
        self.assertIsInstance(lap.for_car("car_2").record.action, Pit)
        second_record = next(
            record
            for record in runner.decision_log
            if record.car_id == "car_2" and record.lap == 1
        )
        self.assertEqual(second_record.decision_order, 2)
        self.assertEqual(second_record.strategy_label, StrategyLabel.COVER)
        self.assertEqual(
            tuple(
                decision.car_id
                for decision in second_record.observed_current_lap_decisions
            ),
            ("car_1",),
        )

    def test_decision_order_updates_after_position_change(self):
        actions = (
            (Pit("M1"), StayOut()),
            (StayOut(), Pit("M1")),
            (StayOut(), Pit("M1")),
        )
        runner, _ = self._runner((0.0, 0.2, 0.4), actions)
        runner.start()
        runner.step()
        runner.step()

        lap_two = tuple(
            record
            for record in runner.decision_log
            if record.lap == 2
        )
        by_order = tuple(
            record.car_id for record in sorted(lap_two, key=lambda item: item.decision_order)
        )
        self.assertEqual(by_order, ("car_2", "car_3", "car_1"))


class FixedPlanRaceControllerTests(unittest.TestCase):
    def fixed_setup(self, config=None):
        config = config or tied_three_lap_config()
        comparison = recover_all_plans(FullRaceOptimizer(config))
        plans_by_set = {
            plan.starting_tire_set_id: plan for plan in comparison.plans
        }
        selected_plans = (
            plans_by_set["S1"],
            plans_by_set["M1"],
            plans_by_set["H1"],
        )
        race_entries = entries()
        controllers = tuple(
            FixedPlanRaceController(entry.car_id, plan)
            for entry, plan in zip(race_entries, selected_plans)
        )
        environment = MultiCarRaceEnvironment(config, race_entries)
        return selected_plans, controllers, environment

    def test_fixed_controller_implements_standard_protocol(self):
        _, controllers, _ = self.fixed_setup()
        self.assertTrue(all(isinstance(controller, RaceController) for controller in controllers))

    def test_three_fixed_plans_execute_exact_actions_and_times(self):
        plans, controllers, environment = self.fixed_setup()
        result = MultiCarRaceRunner(environment, controllers).run_to_finish()

        offsets = {entry.car_id: entry.initial_time_offset for entry in entries()}
        for plan, controller in zip(plans, controllers):
            car_result = result.environment_result.for_car(controller.car_id)
            self.assertAlmostEqual(
                car_result.total_time,
                plan.predicted_total_time + offsets[controller.car_id],
            )
            self.assertEqual(
                tuple(record.action for record in car_result.lap_history),
                tuple(lap.action for lap in plan.laps),
            )
            self.assertEqual(
                tuple(
                    record.lap
                    for record in car_result.lap_history
                    if isinstance(record.action, Pit)
                ),
                plan.pit_laps,
            )

        decisions = tuple(record for record in result.decision_log if record.lap)
        self.assertTrue(
            all(record.strategy_label is StrategyLabel.PLANNED for record in decisions)
        )
        self.assertTrue(all(record.reason.startswith("Fixed plan lap") for record in decisions))

    def test_fixed_plan_pit_reason_names_both_compounds(self):
        plans, controllers, environment = self.fixed_setup()
        result = MultiCarRaceRunner(environment, controllers).run_to_finish()
        for plan, controller in zip(plans, controllers):
            pit_record = next(
                record
                for record in result.decision_log
                if record.car_id == controller.car_id
                and record.lap in plan.pit_laps
            )
            self.assertIn(plan.compound_sequence[0].value, pit_record.reason)
            self.assertIn(plan.compound_sequence[1].value, pit_record.reason)

    def test_performance_mismatch_is_rejected_before_reset(self):
        plans, _, _ = self.fixed_setup()
        race_entries = (
            CarEntry(
                "car_1",
                "First Car",
                CarPerformanceParameters(clean_air_pace_offset=-0.1),
            ),
            entries()[1],
            entries()[2],
        )
        environment = MultiCarRaceEnvironment(tied_three_lap_config(), race_entries)
        controllers = tuple(
            FixedPlanRaceController(entry.car_id, plan)
            for entry, plan in zip(race_entries, plans)
        )

        with self.assertRaisesRegex(PlanDeviationError, "performance"):
            MultiCarRaceRunner(environment, controllers).start()
        self.assertFalse(environment.has_started)

    def test_race_length_mismatch_is_rejected_before_reset(self):
        plans, controllers, _ = self.fixed_setup()
        longer = replace(tied_three_lap_config(), race_laps=4)
        environment = MultiCarRaceEnvironment(longer, entries())
        controllers = tuple(
            FixedPlanRaceController(entry.car_id, plan)
            for entry, plan in zip(entries(), plans)
        )

        with self.assertRaisesRegex(PlanDeviationError, "3 laps.*4"):
            MultiCarRaceRunner(environment, controllers).start()
        self.assertFalse(environment.has_started)


class PlanAwareReactiveControllerTests(unittest.TestCase):
    def setUp(self):
        # These tests isolate undercut responses on a prescribed Soft opening;
        # starting-policy randomness is tested separately.
        selector = patch('full_race.starting_game.reactive_start',
                         return_value=(self.soft_plan, (self.soft_plan,), 0))
        selector.start()
        self.addCleanup(selector.stop)

    @classmethod
    def setUpClass(cls):
        cls.config = SINGAPORE_2019_FULL_RACE.config
        comparison = recover_all_plans(FullRaceOptimizer(cls.config))
        cls.soft_plan = next(
            plan
            for plan in comparison.plans
            if plan.starting_tire_set_id == "S1"
        )
        cls.windows = calculate_plan_pit_windows(cls.config, cls.soft_plan)
        cls.target_lap = cls.soft_plan.pit_stops[0].pit_lap

    def _runner(self, rival_gap, rival_pit_lap):
        race_entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.0),
            CarEntry("car_2", "Second Car", initial_time_offset=rival_gap),
            CarEntry("car_3", "Third Car", initial_time_offset=5.0),
        )
        second_actions = tuple(
            Pit("H1") if lap == rival_pit_lap else StayOut()
            for lap in range(1, self.config.race_laps + 1)
        )
        third_actions = tuple(
            Pit("H1") if lap == self.target_lap else StayOut()
            for lap in range(1, self.config.race_laps + 1)
        )
        controllers = (
            PlanAwareReactiveController("car_1", self.config, self.windows),
            ScriptedController("car_2", second_actions, start_set="S1"),
            ScriptedController("car_3", third_actions, start_set="S1"),
        )
        return MultiCarRaceRunner(
            MultiCarRaceEnvironment(self.config, race_entries),
            controllers,
        )

    def _run_through(self, runner, lap):
        runner.start()
        for _ in range(lap):
            runner.step()

    def test_close_direct_follower_triggers_cover_inside_broad_window(self):
        response_lap = self.target_lap - 1
        runner = self._runner(rival_gap=0.1, rival_pit_lap=response_lap - 1)
        self._run_through(runner, response_lap)

        decision = next(
            record
            for record in runner.decision_log
            if record.car_id == "car_1" and record.lap == response_lap
        )
        self.assertEqual(decision.strategy_label, StrategyLabel.COVER)
        self.assertEqual(decision.action.set_id, "H1")
        self.assertIn("estimated one-lap undercut gain", decision.reason)

    def test_distant_follower_does_not_trigger_cover(self):
        response_lap = self.target_lap - 1
        runner = self._runner(rival_gap=1.0, rival_pit_lap=response_lap - 1)
        self._run_through(runner, response_lap)

        decision = next(
            record
            for record in runner.decision_log
            if record.car_id == "car_1" and record.lap == response_lap
        )
        self.assertEqual(decision.strategy_label, StrategyLabel.PLANNED)
        self.assertIsInstance(decision.action, StayOut)

    def test_rival_stop_whose_response_is_before_window_is_ignored(self):
        earliest = min(self.windows.stops[0].broad_laps)
        runner = self._runner(rival_gap=0.01, rival_pit_lap=earliest - 2)
        self._run_through(runner, earliest)

        first_car_records = tuple(
            record
            for record in runner.decision_log
            if record.car_id == "car_1" and record.lap is not None
        )
        self.assertFalse(
            any(
                record.strategy_label is StrategyLabel.COVER
                for record in first_car_records
            )
        )

    def test_covered_stop_suppresses_target_and_complete_race_is_legal(self):
        response_lap = self.target_lap - 1
        runner = self._runner(rival_gap=0.1, rival_pit_lap=response_lap - 1)
        result = runner.run_to_finish()

        first_result = result.environment_result.for_car("car_1")
        first_pits = tuple(
            record.lap
            for record in first_result.lap_history
            if isinstance(record.action, Pit)
        )
        self.assertEqual(first_pits, (response_lap,))
        self.assertTrue(first_result.legal_finish)
        target_decision = next(
            record
            for record in result.decision_log
            if record.car_id == "car_1" and record.lap == self.target_lap
        )
        self.assertIsInstance(target_decision.action, StayOut)


class SequentialGameTheoryControllerTests(unittest.TestCase):
    def _setup(self, reaction_time):
        config = replace(
            tied_three_lap_config(),
            pit_reaction_time_seconds=reaction_time,
        )
        plans = recover_all_plans(FullRaceOptimizer(config)).plans
        race_entries = (
            CarEntry("car_1", "First Car", initial_time_offset=0.0),
            CarEntry("car_2", "Second Car", initial_time_offset=0.2),
            CarEntry("car_3", "Third Car", initial_time_offset=0.4),
        )
        controllers = tuple(
            SequentialGameTheoryController(entry.car_id, config, plan)
            for entry, plan in zip(race_entries, plans)
        )
        runner = MultiCarRaceRunner(
            MultiCarRaceEnvironment(config, race_entries), controllers
        )
        return config, plans, controllers, runner

    def test_position_is_derived_from_one_finish_time_vector(self):
        outcome = PredictedGameOutcome.from_times_and_actions(
            (
                ("first", 5960.3),
                ("second", 5961.1),
                ("third", 5965.2),
            ),
            (
                ("first", Pit("H1")),
                ("second", Pit("H1")),
                ("third", StayOut()),
            ),
        )
        self.assertEqual(outcome.predicted_order, ("first", "second", "third"))
        self.assertEqual(outcome.position_for("first"), 1)
        self.assertEqual(outcome.time_for("second"), 5961.1)

    def test_leaf_time_equals_immediate_cost_plus_bellman_continuation(self):
        config, _, controllers, runner = self._setup(reaction_time=0.0)
        start = runner.start()
        runner.step()
        analysis = controllers[0].decision_history[0]
        evaluation = analysis.evaluations[0]
        action = evaluation.action
        own = start.for_car("car_1").own
        state = controllers[0]._estimated_states(start.for_car("car_1"))["car_1"]
        immediate = transition(config, state, action)
        future = FullRaceStrategySolver(config).solve_state(
            immediate.next_state
        ).remaining_time
        expected = own.elapsed_time + immediate.immediate_time + future
        self.assertAlmostEqual(
            evaluation.outcome.time_for("car_1"), expected
        )

    def test_perfect_information_builds_complete_backward_induction_tree(self):
        _, _, controllers, runner = self._setup(reaction_time=0.0)
        result = runner.run_to_finish()

        self.assertTrue(result.environment_result.for_car("car_1").legal_finish)
        first_analysis = controllers[0].decision_history[0]
        self.assertTrue(first_analysis.perfect_prior_information)
        self.assertGreaterEqual(len(first_analysis.evaluations), 2)
        for evaluation in first_analysis.evaluations:
            self.assertEqual(len(evaluation.outcome.chosen_actions), 3)
            self.assertEqual(
                set(evaluation.outcome.predicted_order),
                {"car_1", "car_2", "car_3"},
            )
        self.assertEqual(
            first_analysis.selected_action,
            min(
                first_analysis.evaluations,
                key=lambda item: (
                    item.outcome.position_for("car_1"),
                    item.outcome.time_for("car_1"),
                ),
            ).action,
        )

    def test_hidden_prior_commitment_forces_independent_follower_action(self):
        _, plans, controllers, runner = self._setup(reaction_time=1.0)
        runner.start()
        runner.step()

        second = controllers[1].decision_history[0]
        self.assertFalse(second.perfect_prior_information)
        self.assertEqual(second.evaluations, ())
        self.assertEqual(second.selected_action, plans[1].laps[0].action)
        record = next(
            item
            for item in runner.decision_log
            if item.car_id == "car_2" and item.lap == 1
        )
        self.assertEqual(record.observed_current_lap_decisions, ())
        self.assertIn("hidden", record.reason)


if __name__ == "__main__":
    unittest.main()
