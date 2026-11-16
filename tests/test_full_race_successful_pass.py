"""Successful split-lap timing, wear, isolation, and next-lap counterattacks."""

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


class SuccessfulPassTests(unittest.TestCase):
    def test_resolution_parameter_domains(self):
        for gap in (0, -1, float('nan'), float('inf')):
            with self.subTest(gap=gap), self.assertRaises(ValueError):
                replace(TrackInteractionParameters.balanced(), minimum_successful_pass_gap_seconds=gap)
        with self.assertRaises(TypeError):
            PassingParameters(apply_successful_passes='yes')

    def environment(self, fraction=.6, advantage=1, third_gap=30, third_pace_offset=0, **changes):
        base = tied_three_lap_config()
        config = replace(
            base, track_interactions=replace(TrackInteractionParameters.balanced(), primary_overtake_point_fraction=fraction),
            passing=PassingParameters(PassingMode.DETERMINISTIC),
            pace_mode_models=standard_pace_mode_models(),
            rules=replace(base.rules, minimum_distinct_dry_compounds=1),
        )
        config = replace(config, **changes)
        # Historical isolated-mode regression; 5.8 has separate field tests.
        config = replace(config, passing=replace(config.passing, resolve_three_car_interactions=False))
        env = MultiCarRaceEnvironment(config, (
            CarEntry('third', 'Third Car', CarPerformanceParameters(third_pace_offset), third_gap),
            CarEntry('second', 'Second Car', CarPerformanceParameters(-advantage), .25),
            CarEntry('first', 'First Car'),
        ))
        env.reset({car.car_id: SelectStartingTire('H1') for car in env.entries})
        return env

    def step(self, env, **overrides):
        actions = {car.car_id: StayOut() for car in env.entries}
        actions.update(overrides)
        return env.step(actions)

    def test_success_swaps_positions_and_gap_matches_post_pass_timing(self):
        env = self.environment()
        lap = self.step(env)
        selected = lap.passing_outcomes[0]
        self.assertTrue(selected.applied_to_classification)
        self.assertEqual(selected.branch, PassBranch.PASS)
        timing = selected.successful_timing
        self.assertAlmostEqual(timing.finishing_gap, .648)
        self.assertAlmostEqual(timing.raw_finishing_gap, .2 + timing.cars[1].post_time - timing.cars[0].post_time)
        self.assertEqual([car.car_id for car in lap.ending_classification.ordered_cars], ['second', 'first', 'third'])
        first, second = lap.for_car('first').record, lap.for_car('second').record
        self.assertAlmostEqual(first.cumulative_time - second.cumulative_time, timing.finishing_gap)
        self.assertAlmostEqual(lap.ending_classification.for_car('first').gap_to_car_ahead, timing.finishing_gap)
        for record in (first, second):
            self.assertAlmostEqual(record.total_time, record.time_breakdown.total_time + record.pit_loss)
            self.assertGreaterEqual(record.time_breakdown.passing_timing_adjustment, 0)
            self.assertEqual(record.resulting_state.current_tire_age, 1)
            self.assertEqual(record.resulting_state.lap, 2)
        for segment in timing.cars:
            self.assertAlmostEqual(
                lap.for_car(segment.car_id).record.total_time,
                segment.pre_time + segment.post_time + segment.synchronization_loss + segment.minimum_gap_loss,
            )

    def test_earlier_pass_separates_faster_new_leader_more(self):
        gaps = [self.step(self.environment(fraction=f)).passing_outcomes[0].successful_timing.finishing_gap
                for f in (.5, .6, .9)]
        self.assertAlmostEqual(gaps[0], .76)
        self.assertAlmostEqual(gaps[1], .648)
        self.assertAlmostEqual(gaps[2], .312)
        self.assertGreater(gaps[0], gaps[1])
        self.assertGreater(gaps[1], gaps[2])

    def test_following_effects_and_wear_split_without_double_rounding(self):
        env = self.environment()
        lap = self.step(env, second=StayOut(DriverPaceMode.PUSH))
        first, second = lap.for_car('first').record, lap.for_car('second').record
        self.assertAlmostEqual(second.time_breakdown.dirty_air_loss, .6 * .2625)
        self.assertAlmostEqual(second.time_breakdown.close_range_time_gain, .6 * .125)
        self.assertAlmostEqual(first.time_breakdown.dirty_air_loss, .4 * .27)
        self.assertAlmostEqual(first.time_breakdown.close_range_time_gain, .4 * .15)
        self.assertEqual(second.wear_increment_units, round(130 * (1 + .6 * .875 * .1)))
        self.assertEqual(first.wear_increment_units, round(100 * (1 + .4 * .9 * .1)))
        self.assertEqual(second.resulting_state.effective_wear_units, second.wear_increment_units)
        timing = lap.passing_outcomes[0].successful_timing
        self.assertEqual(timing.cars[0].post_following.strength, 0)
        self.assertEqual(timing.cars[1].post_following.car_ahead_id, 'second')

    def test_zero_and_full_fraction_boundaries(self):
        start = self.step(self.environment(fraction=0))
        end = self.step(self.environment(fraction=1))
        self.assertAlmostEqual(end.passing_outcomes[0].successful_timing.finishing_gap, .2)
        self.assertEqual(start.for_car('second').record.time_breakdown.dirty_air_loss, 0)
        self.assertEqual(end.for_car('first').record.time_breakdown.dirty_air_loss, 0)
        self.assertGreater(start.passing_outcomes[0].successful_timing.finishing_gap, .2)

    def test_caught_again_minimum_gap_is_logged_without_second_pass(self):
        env = self.environment(advantage=-1,
            passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=-10))
        lap = self.step(env)
        selected = lap.passing_outcomes[0]
        self.assertLess(selected.successful_timing.raw_finishing_gap, 0)
        self.assertAlmostEqual(selected.successful_timing.finishing_gap, .01)
        self.assertGreater(selected.successful_timing.cars[1].minimum_gap_loss, 0)
        self.assertAlmostEqual(lap.ending_classification.for_car('first').gap_to_car_ahead, .01)
        self.assertEqual(lap.ending_classification.ordered_cars[0].car_id, 'second')

    def test_next_lap_counterattack_is_allowed_and_can_succeed(self):
        env = self.environment(fraction=.9, advantage=.2,
            passing=PassingParameters(PassingMode.STOCHASTIC, seed=4))
        initial = self.step(env)
        self.assertTrue(initial.passing_outcomes[0].applied_to_classification)
        self.assertAlmostEqual(initial.passing_outcomes[0].successful_timing.finishing_gap, .232)
        counter = self.step(env, first=StayOut(DriverPaceMode.PUSH), second=StayOut(DriverPaceMode.CONSERVE))
        selected = counter.passing_outcomes[0]
        self.assertEqual(selected.attacker_id, 'first')
        self.assertTrue(selected.assessment.eligible)
        self.assertTrue(selected.applied_to_classification)
        self.assertEqual(counter.ending_classification.ordered_cars[0].car_id, 'first')

    def test_background_delay_is_charged_once_in_split_segments(self):
        # Lap one pits everyone; lap two starts with the same offset and fresh tires.
        env = self.environment(advantage=.2, background_traffic=BackgroundTrafficParameters(True, 1, .8, 4),
            passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=-10))
        self.step(env, **{car.car_id: Pit('M1') for car in env.entries})
        lap = self.step(env)
        selected = lap.passing_outcomes[0]
        self.assertTrue(selected.applied_to_classification)
        for segment in selected.successful_timing.cars:
            record = lap.for_car(segment.car_id).record
            self.assertAlmostEqual(record.time_breakdown.background_traffic_loss, .8)
            # Clean pace + segment following effects + .8 total background delay.
            expected = (record.time_breakdown.clean_air_time + record.time_breakdown.dirty_air_loss
                        - record.time_breakdown.close_range_time_gain + .8)
            self.assertAlmostEqual(segment.pre_time + segment.post_time, expected)
            self.assertIsNotNone(record.resolved_traffic)

    def test_multiple_eligible_pairs_and_third_car_following_are_deferred(self):
        for gap, reason in ((.4, 'MULTIPLE_ELIGIBLE_PAIRS'), (1, 'THIRD_CAR_FOLLOWING')):
            lap = self.step(self.environment(third_gap=gap))
            selected = lap.passing_outcomes[0]
            self.assertEqual(selected.branch, PassBranch.PASS)
            self.assertFalse(selected.applied_to_classification)
            self.assertEqual(selected.deferred_reason, reason)
            self.assertIsNone(selected.successful_timing)

    def test_third_car_order_conflict_is_deferred(self):
        env = self.environment(third_pace_offset=-50)
        lap = self.step(env)
        selected = lap.passing_outcomes[0]
        self.assertEqual(selected.deferred_reason, 'THIRD_CAR_ORDER_CONFLICT')
        self.assertFalse(selected.applied_to_classification)

    def test_no_pass_and_diagnostic_mode_keep_the_previous_timing(self):
        for parameters in (PassingParameters(PassingMode.DETERMINISTIC, score_threshold=10, apply_failed_passes=False),
                           PassingParameters(PassingMode.DETERMINISTIC, apply_successful_passes=False)):
            env = self.environment(passing=parameters)
            lap = self.step(env)
            self.assertFalse(lap.passing_outcomes[0].applied_to_classification)
            self.assertEqual(lap.for_car('first').record.time_breakdown.passing_timing_adjustment, 0)
            self.assertEqual(lap.for_car('second').record.time_breakdown.passing_timing_adjustment, 0)

    def test_controlled_laps_and_pit_participants_are_not_resolved(self):
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            env = self.environment(race_control_events=(RaceControlEvent(1, state, 1),))
            self.assertTrue(all(not item.applied_to_classification for item in self.step(env).passing_outcomes))
        self.assertFalse(self.step(self.environment(), first=Pit('M1')).passing_outcomes[0].applied_to_classification)

    def test_full_race_replay_preserves_one_lap_per_car(self):
        results = []
        for _ in range(2):
            env = self.environment(fraction=.9, advantage=.2,
                passing=PassingParameters(PassingMode.STOCHASTIC, seed=4))
            self.step(env)
            self.step(env, first=StayOut(DriverPaceMode.PUSH), second=StayOut(DriverPaceMode.CONSERVE))
            self.step(env)
            result = env.result()
            self.assertTrue(all(car.legal_finish and len(car.lap_history) == 3 for _, car in result.cars))
            results.append(result)
        self.assertEqual(results[0], results[1])
