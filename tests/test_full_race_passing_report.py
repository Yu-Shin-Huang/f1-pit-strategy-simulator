"""Probability audits, actionable logs, and state-independent exact replay."""

import unittest
from dataclasses import replace

from full_race.models import (
    BackgroundTrafficParameters, PassingMode, PassingParameters, Pit,
    RaceControlEvent, RaceControlState, SelectStartingTire, StayOut,
)
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.passing_examples import create_example_environment
from full_race.passing_report import format_passing_lap, validate_passing_probabilities, verify_passing_replay
from models import TireCompound


def starts(env):
    return {car.car_id: SelectStartingTire(TireCompound.HARD.value) for car in env.entries}


def step(env):
    return env.step({car.car_id: StayOut() for car in env.entries})


def changed_outcome(lap, selected, index=0):
    outcomes = list(lap.passing_outcomes)
    outcomes[index] = selected
    return replace(lap, passing_outcomes=tuple(outcomes))


class PassingReportTests(unittest.TestCase):
    def test_readable_success_and_failure_logs_show_probability_selection_and_timing(self):
        success = create_example_environment(.6, .2, 4)
        lap = step(success)
        log = format_passing_lap(success.config, lap)
        self.assertIn('P(pass)=35.339%; draw=0.236048 => PASS [APPLIED]', log)
        self.assertIn('final pair gap=0.328 s', log)
        self.assertIn('Score=-0.120833', log)
        self.assertIn('wear increment=', log)
        self.assertIn('cumulative=', log)
        failure = create_example_environment(.6, .6875, 2)
        failed = step(failure)
        log = format_passing_lap(failure.config, failed)
        self.assertIn('P(pass)=86.216%; draw=0.956034 => NO_PASS [APPLIED]', log)
        self.assertIn('defender loss=0.100 s', log)
        self.assertIn('final blocking=0.394 s', log)
        self.assertIn('point obstruction=0.090 s', log)

    def test_exclusion_logs_have_no_draw_and_distinguish_overlapping_attempts(self):
        original = create_example_environment(.6, .2, 4)
        env = MultiCarRaceEnvironment(original.config, tuple(
            replace(car, initial_time_offset=.4) if car.car_id == 'third' else car for car in original.entries))
        env.reset(starts(env))
        log = format_passing_lap(env.config, step(env))
        self.assertIn('Excluded: ALREADY_BATTLED; P(pass)=0%; draw=none', log)

    def test_wrong_probability_and_inconsistent_draw_are_rejected(self):
        env = create_example_environment(.6, .2, 4)
        lap = step(env)
        selected = lap.passing_outcomes[0]
        bad_probability = replace(selected, assessment=replace(selected.assessment, probability=.99))
        with self.assertRaisesRegex(ValueError, 'logistic score mapping'):
            validate_passing_probabilities(env.config, changed_outcome(lap, bad_probability))
        with self.assertRaisesRegex(ValueError, 'selection rule'):
            validate_passing_probabilities(env.config, changed_outcome(lap, replace(selected, draw=.99)))
        for draw in (None, -1, 1, float('nan')):
            with self.subTest(draw=draw), self.assertRaises(ValueError):
                validate_passing_probabilities(env.config, changed_outcome(lap, replace(selected, draw=draw)))

    def test_excluded_pair_cannot_claim_probability_or_draw(self):
        env = create_example_environment(.6, .2, 4)
        lap = step(env)
        excluded = lap.passing_outcomes[1]
        bad = replace(excluded, assessment=replace(excluded.assessment, probability=.1))
        with self.assertRaisesRegex(ValueError, 'excluded pair'):
            validate_passing_probabilities(env.config, changed_outcome(lap, bad, 1))

    def test_deterministic_logs_explain_probability_is_a_reference_not_a_draw(self):
        source = create_example_environment(.6, 1, 4)
        config = replace(source.config, passing=PassingParameters(PassingMode.DETERMINISTIC))
        env = MultiCarRaceEnvironment(config, source.entries)
        env.reset(starts(env))
        lap = step(env)
        log = format_passing_lap(config, lap)
        self.assertIn('probability is a logistic reference', log)
        self.assertIn('draw=none => PASS', log)
        with self.assertRaisesRegex(ValueError, 'must not draw'):
            validate_passing_probabilities(config, changed_outcome(lap, replace(lap.passing_outcomes[0], draw=.2)))

    def test_exact_complete_replay_and_partial_prefix_are_distinguished(self):
        env = create_example_environment(.6, .2, 4)
        first = step(env)
        partial = verify_passing_replay(env.config, env.entries, starts(env), env.history)
        self.assertFalse(partial.complete_race)
        self.assertEqual(partial.verified_laps, 1)
        step(env)
        verified = verify_passing_replay(env.config, env.entries, starts(env), env.history)
        self.assertTrue(verified.complete_race)
        self.assertEqual(verified.verified_laps, 2)
        self.assertEqual(verified.final_order, tuple(car.car_id for car in env.result().final_classification.ordered_cars))
        self.assertEqual(verified.eligible_attempts, 2)
        self.assertEqual(env.history[0], first)

    def test_tampered_timing_and_wrong_seed_are_detected(self):
        env = create_example_environment(.6, .2, 4)
        lap = step(env)
        car = lap.car_results[0]
        corrupted = replace(lap, car_results=(replace(car, record=replace(car.record, total_time=999)),) + lap.car_results[1:])
        with self.assertRaisesRegex(ValueError, 'lap 1: car_results'):
            verify_passing_replay(env.config, env.entries, starts(env), (corrupted,))
        wrong = replace(env.config, passing=replace(env.config.passing, seed=9))
        with self.assertRaisesRegex(ValueError, 'mode/seed mismatch'):
            verify_passing_replay(wrong, env.entries, starts(env), env.history)
        with self.assertRaisesRegex(ValueError, 'contiguous prefix'):
            verify_passing_replay(env.config, env.entries, starts(env), (replace(lap, completed_lap=2),))
        with self.assertRaisesRegex(ValueError, 'at least one'):
            verify_passing_replay(env.config, env.entries, starts(env), ())

    def test_formatting_auditing_and_replay_do_not_advance_live_rng_or_state(self):
        envs = [create_example_environment(.6, .2, 4) for _ in range(2)]
        initial = [step(env) for env in envs]
        before = envs[0].state
        for _ in range(3):
            format_passing_lap(envs[0].config, initial[0])
            validate_passing_probabilities(envs[0].config, initial[0])
            verify_passing_replay(envs[0].config, envs[0].entries, starts(envs[0]), envs[0].history)
        self.assertEqual(envs[0].state, before)
        self.assertEqual(step(envs[0]), step(envs[1]))

    def test_background_and_controlled_outlap_replay_are_exact(self):
        for events in ((), (RaceControlEvent(2, RaceControlState.VSC, 1),)):
            source = create_example_environment(.6, .2, 4)
            config = replace(source.config, background_traffic=BackgroundTrafficParameters(True, .6, .8, 7),
                             race_control_events=events)
            env = MultiCarRaceEnvironment(config, source.entries)
            env.reset(starts(env))
            env.step({car.car_id: Pit(TireCompound.MEDIUM.value) for car in env.entries})
            step(env)
            for lap in env.history:
                validate_passing_probabilities(config, lap)
            verified = verify_passing_replay(config, env.entries, starts(env), env.history)
            self.assertTrue(verified.complete_race)
            self.assertIsNotNone(env.history[1].for_car('first').record.resolved_traffic)

    def test_disabled_passing_and_diagnostic_only_logs_are_supported(self):
        source = create_example_environment(.6, .2, 4)
        for parameters in (PassingParameters(), replace(source.config.passing, apply_successful_passes=False,
                                                        apply_failed_passes=False)):
            config = replace(source.config, passing=parameters)
            env = MultiCarRaceEnvironment(config, source.entries)
            env.reset(starts(env))
            lap = step(env)
            log = format_passing_lap(config, lap)
            self.assertIn('No passing evaluations' if parameters.mode is PassingMode.DISABLED else 'DIAGNOSTIC', log)
            self.assertEqual(verify_passing_replay(config, env.entries, starts(env), env.history).applied_battles, 0)
