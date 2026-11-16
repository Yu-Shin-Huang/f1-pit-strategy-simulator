"""No Pass costs, blocked timing crossovers, and isolated-pair lifecycle."""

import unittest
from dataclasses import replace

from full_race.models import (
    BackgroundTrafficParameters, CarPerformanceParameters, DriverPaceMode,
    PassingMode, PassingParameters, Pit, RaceControlEvent, RaceControlState,
    SelectStartingTire, StayOut, TrackInteractionParameters, standard_pace_mode_models,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.passing import PassBranch
from tests.test_full_race_solver import tied_three_lap_config


def environment(advantage=0, gap=.25, third_gap=30, apply=True, **changes):
    base = tied_three_lap_config()
    config = replace(base,
        track_interactions=TrackInteractionParameters.balanced(),
        passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=20, apply_failed_passes=apply),
        pace_mode_models=standard_pace_mode_models(),
        rules=replace(base.rules, minimum_distinct_dry_compounds=1))
    config = replace(config, **changes)
    # Historical isolated-mode regression; 5.8 has separate field tests.
    config = replace(config, passing=replace(config.passing, resolve_three_car_interactions=False))
    env = MultiCarRaceEnvironment(config, (
        CarEntry('first', 'First Car'),
        CarEntry('second', 'Second Car', CarPerformanceParameters(-advantage), gap),
        CarEntry('third', 'Third Car', initial_time_offset=third_gap),
    ))
    env.reset({car.car_id: SelectStartingTire('H1') for car in env.entries})
    return env


def step(env, **overrides):
    actions = {car.car_id: StayOut() for car in env.entries}
    actions.update(overrides)
    return env.step(actions)


class FailedPassTests(unittest.TestCase):
    def test_discussed_gaps_from_seeded_environment_runs(self):
        for advantage, projected, gap, blocked in ((-.0125, .4, .5, 0),
                                                   (.3275, .06, .16, 0),
                                                   (.6875, -.3, .15, .35)):
            with self.subTest(advantage=advantage):
                env = environment(advantage, passing=PassingParameters(PassingMode.STOCHASTIC, seed=2))
                lap = step(env)
                outcome = lap.passing_outcomes[0]
                self.assertEqual(outcome.branch, PassBranch.NO_PASS)
                self.assertTrue(outcome.applied_to_classification)
                self.assertIsNone(outcome.successful_timing)
                timing = outcome.failed_timing
                self.assertAlmostEqual(timing.projected_gap, projected)
                self.assertAlmostEqual(timing.failed_attempt_loss, .1)
                self.assertAlmostEqual(timing.finishing_gap, gap)
                self.assertAlmostEqual(timing.blocking_delay, blocked)
                self.assertAlmostEqual(lap.ending_classification.for_car('second').gap_to_car_ahead, gap)
                self.assertEqual(lap.ending_classification.ordered_cars[0].car_id, 'first')

    def test_only_follower_time_changes_and_wear_and_physical_age_are_unchanged(self):
        enabled, disabled = environment(.8), environment(.8, apply=False)
        actual, baseline = step(enabled, second=StayOut(DriverPaceMode.PUSH)), step(disabled, second=StayOut(DriverPaceMode.PUSH))
        self.assertEqual(actual.for_car('first').record, baseline.for_car('first').record)
        self.assertEqual(actual.for_car('third').record, baseline.for_car('third').record)
        new, old = actual.for_car('second').record, baseline.for_car('second').record
        timing = actual.passing_outcomes[0].failed_timing
        self.assertAlmostEqual(new.total_time - old.total_time, timing.failed_attempt_loss + timing.blocking_delay)
        self.assertAlmostEqual(new.total_time, new.time_breakdown.total_time + new.pit_loss)
        self.assertAlmostEqual(new.cumulative_time, .25 + new.total_time)
        self.assertEqual(new.resulting_state, old.resulting_state)
        self.assertEqual(new.wear_increment_units, old.wear_increment_units)
        self.assertEqual(new.following_effect, old.following_effect)
        self.assertEqual(new.resulting_state.current_tire_age, 1)
        self.assertEqual(new.resulting_state.lap, 2)

    def test_background_and_dirty_air_are_already_in_projected_times(self):
        envs = [environment(apply=apply, background_traffic=BackgroundTrafficParameters(True, 1, .8, 7))
                for apply in (True, False)]
        laps = []
        for env in envs:
            step(env, **{car.car_id: Pit('M1') for car in env.entries})
            laps.append(step(env))
        actual, baseline = laps
        timing = actual.passing_outcomes[0].failed_timing
        self.assertIsNotNone(timing)
        for car in ('first', 'second'):
            self.assertEqual(actual.for_car(car).record.time_breakdown.background_traffic_loss, .8)
        self.assertEqual(actual.for_car('first').record, baseline.for_car('first').record)
        self.assertAlmostEqual(actual.for_car('second').record.total_time - baseline.for_car('second').record.total_time,
                               timing.failed_attempt_loss + timing.blocking_delay)
        self.assertAlmostEqual(timing.projected_gap, baseline.ending_classification.for_car('second').gap_to_car_ahead)

    def test_outside_range_zero_opportunity_and_pitting_receive_no_cost(self):
        outside = step(environment(gap=.8))
        no_zone = step(environment(track_interactions=replace(TrackInteractionParameters.balanced(), passing_opportunity_quality=0)))
        pit = step(environment(), second=Pit('M1'))
        for lap in (outside, no_zone, pit):
            selected = lap.passing_outcomes[0]
            self.assertEqual(selected.branch, PassBranch.NOT_ELIGIBLE)
            self.assertFalse(selected.applied_to_classification)
            self.assertIsNone(selected.failed_timing)
            self.assertEqual(lap.for_car('second').record.time_breakdown.passing_timing_adjustment, 0)

    def test_controlled_laps_receive_no_failed_attempt_loss(self):
        for status in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            env = environment(race_control_events=(RaceControlEvent(1, status, 1),))
            lap = step(env)
            self.assertTrue(all(o.failed_timing is None for o in lap.passing_outcomes))
            self.assertEqual(lap.for_car('second').record.time_breakdown.passing_timing_adjustment, 0)

    def test_multiple_pairs_third_car_following_and_order_conflicts_are_deferred(self):
        for kwargs, reason in (({'third_gap': .4}, 'MULTIPLE_ELIGIBLE_PAIRS'),
                               ({'third_gap': 1}, 'THIRD_CAR_FOLLOWING'),
                               ({'advantage': -5, 'third_gap': 2.5}, 'THIRD_CAR_ORDER_CONFLICT')):
            lap = step(environment(**kwargs))
            selected = lap.passing_outcomes[0]
            self.assertEqual(selected.branch, PassBranch.NO_PASS)
            self.assertFalse(selected.applied_to_classification)
            self.assertEqual(selected.deferred_reason, reason)
            self.assertIsNone(selected.failed_timing)
            self.assertEqual(lap.for_car('second').record.time_breakdown.passing_timing_adjustment, 0)

    def test_probability_selects_branch_but_does_not_change_gap(self):
        deterministic = step(environment(.3275))
        stochastic = step(environment(.3275, passing=PassingParameters(PassingMode.STOCHASTIC, seed=2)))
        self.assertEqual(deterministic.car_results, stochastic.car_results)
        self.assertEqual(deterministic.passing_outcomes[0].failed_timing, stochastic.passing_outcomes[0].failed_timing)
        self.assertIsNone(deterministic.passing_outcomes[0].draw)
        self.assertIsNotNone(stochastic.passing_outcomes[0].draw)

    def test_zero_failed_attempt_loss_still_blocks_a_negative_gap(self):
        env = environment(1, track_interactions=replace(TrackInteractionParameters.balanced(), failed_attack_time_loss=0))
        lap = step(env)
        timing = lap.passing_outcomes[0].failed_timing
        self.assertEqual(timing.failed_attempt_loss, 0)
        self.assertGreater(timing.blocking_delay, 0)
        self.assertAlmostEqual(timing.finishing_gap, .15)

    def test_attempt_can_repeat_on_next_lap_without_a_cooldown(self):
        env = environment(.6875, passing=PassingParameters(PassingMode.STOCHASTIC, seed=2))
        initial = step(env)
        self.assertAlmostEqual(initial.passing_outcomes[0].failed_timing.finishing_gap, .15)
        following = step(env)
        self.assertTrue(following.passing_outcomes[0].assessment.eligible)
        self.assertEqual(following.passing_outcomes[0].branch, PassBranch.NO_PASS)
        self.assertTrue(following.passing_outcomes[0].applied_to_classification)

    def test_rejected_actions_and_reset_preserve_complete_seeded_replay(self):
        env = environment(.6875, passing=PassingParameters(PassingMode.STOCHASTIC, seed=2))
        with self.assertRaises(ValueError):
            step(env, second=Pit('H1'))
        results = []
        for _ in range(2):
            env.reset({car.car_id: SelectStartingTire('H1') for car in env.entries})
            for _ in range(env.config.race_laps):
                step(env)
            results.append(env.result())
        self.assertEqual(results[0], results[1])
        self.assertTrue(all(car.legal_finish and len(car.lap_history) == 3 for _, car in results[0].cars))

    def test_application_toggle_requires_a_boolean(self):
        with self.assertRaises(TypeError):
            PassingParameters(apply_failed_passes='yes')
