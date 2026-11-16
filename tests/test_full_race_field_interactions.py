"""Three-car priority, segment following, battle losses, and no silent passes."""

import random
import unittest
from collections import Counter
from dataclasses import replace

from full_race.models import (
    BackgroundTrafficParameters, CarPerformanceParameters, PassingMode, PassingParameters,
    Pit, RaceControlEvent, RaceControlState, SelectStartingTire, StayOut, TrackInteractionParameters,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.passing import PassBranch, PassExclusion
from tests.test_full_race_solver import tied_three_lap_config


def environment(offsets=(0, .25, 4), pace=(0, 0, 0), **changes):
    base = tied_three_lap_config()
    config = replace(base, rules=replace(base.rules, minimum_distinct_dry_compounds=1),
        track_interactions=TrackInteractionParameters.balanced(),
        passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=20))
    config = replace(config, **changes)
    entries = tuple(CarEntry(name, label, CarPerformanceParameters(speed), offset)
                    for name, label, speed, offset in zip(
                        ('first', 'second', 'third'), ('First Car', 'Second Car', 'Third Car'), pace, offsets))
    env = MultiCarRaceEnvironment(config, entries)
    env.reset({entry.car_id: SelectStartingTire('H1') for entry in entries})
    return env


def step(env, **overrides):
    actions = {car.car_id: StayOut() for car in env.entries}
    actions.update(overrides)
    return env.step(actions)


class FieldInteractionTests(unittest.TestCase):
    def assert_consistent(self, env, lap):
        self.assertEqual(len(lap.car_results), 3)
        self.assertEqual({item.car_id for item in lap.car_results}, {'first', 'second', 'third'})
        for car in lap.ending_classification.ordered_cars:
            record = lap.for_car(car.car_id).record
            self.assertAlmostEqual(record.total_time, record.time_breakdown.total_time + record.pit_loss)
            self.assertAlmostEqual(car.cumulative_elapsed_time, record.cumulative_time)
            self.assertEqual(record.resulting_state.lap, lap.completed_lap + 1)
            self.assertEqual(record.resulting_state.current_tire_age, lap.completed_lap)
        participants = Counter(car for outcome in lap.passing_outcomes if outcome.applied_to_classification
                               for car in (outcome.attacker_id, outcome.defender_id))
        self.assertTrue(all(count == 1 for count in participants.values()))
        self.assertTrue(all(car.gap_to_car_ahead >= 0 for car in lap.ending_classification.ordered_cars[1:]))

    def test_equal_battle_losses_benefit_an_uninvolved_third_car_naturally(self):
        fighting = environment()
        no_cost = environment(track_interactions=replace(TrackInteractionParameters.balanced(),
                                                         failed_attack_time_loss=0, defending_time_loss=0))
        actual, baseline = step(fighting), step(no_cost)
        for car in ('first', 'second'):
            self.assertAlmostEqual(actual.for_car(car).record.total_time - baseline.for_car(car).record.total_time, .1)
        self.assertEqual(actual.for_car('third').record, baseline.for_car('third').record)
        self.assertAlmostEqual(baseline.ending_classification.for_car('third').gap_to_leader
                               - actual.ending_classification.for_car('third').gap_to_leader, .1)
        self.assertAlmostEqual(actual.ending_classification.for_car('second').gap_to_car_ahead,
                               baseline.ending_classification.for_car('second').gap_to_car_ahead)
        self.assertAlmostEqual(actual.passing_outcomes[0].failed_timing.defending_loss, .1)
        self.assert_consistent(fighting, actual)

    def test_front_battle_suppresses_overlapping_attempt_and_draw(self):
        env = environment(offsets=(0, .25, .4), pace=(0, -.2, -.3),
                          passing=PassingParameters(PassingMode.STOCHASTIC, seed=2))
        lap = step(env)
        self.assertEqual(lap.passing_outcomes[0].branch, PassBranch.NO_PASS)
        suppressed = lap.passing_outcomes[1]
        self.assertEqual(suppressed.assessment.exclusion, PassExclusion.ALREADY_BATTLED)
        self.assertIsNone(suppressed.draw)
        self.assertFalse(suppressed.applied_to_classification)
        rng = random.Random(2)
        self.assertEqual(lap.passing_outcomes[0].draw, rng.random())
        next_lap = step(env)
        self.assertEqual(next_lap.passing_outcomes[0].draw, rng.random())
        self.assert_consistent(env, lap)
        self.assert_consistent(env, next_lap)

    def test_success_updates_third_cars_neighbor_and_exposure(self):
        env = environment(offsets=(0, .25, .4), pace=(0, -1, -2),
                          passing=PassingParameters(PassingMode.DETERMINISTIC))
        lap = step(env)
        applied = lap.passing_outcomes[0]
        self.assertTrue(applied.applied_to_classification)
        self.assertEqual(applied.branch, PassBranch.PASS)
        self.assertEqual((lap.passing_outcomes[1].attacker_id, lap.passing_outcomes[1].defender_id), ('third', 'first'))
        third = next(t for t in lap.interaction_timings if t.car_id == 'third')
        self.assertEqual(third.pre_following.car_ahead_id, 'second')
        self.assertEqual(third.post_following.car_ahead_id, 'first')
        self.assertGreater(third.point_adjustment + third.finishing_obstruction, 0)
        self.assertEqual([c.car_id for c in lap.ending_classification.ordered_cars], ['second', 'first', 'third'])
        self.assert_consistent(env, lap)

    def test_rear_pair_passes_without_passing_through_the_leader(self):
        env = environment(offsets=(0, .8, 1.05), pace=(0, 0, -4),
                          passing=PassingParameters(PassingMode.DETERMINISTIC))
        lap = step(env)
        selected = lap.passing_outcomes[1]
        self.assertTrue(selected.applied_to_classification)
        self.assertEqual([c.car_id for c in lap.ending_classification.ordered_cars], ['first', 'third', 'second'])
        new_leader = next(t for t in lap.interaction_timings if t.car_id == 'third')
        self.assertEqual(new_leader.post_following.car_ahead_id, 'first')
        self.assertGreater(new_leader.post_following.strength, 0)
        self.assertGreaterEqual(lap.ending_classification.for_car('third').gap_to_car_ahead, .009999)
        self.assert_consistent(env, lap)

    def test_outside_range_fast_car_catches_but_cannot_silently_pass(self):
        env = environment(offsets=(0, 1, 4), pace=(0, -5, -10))
        lap = step(env)
        self.assertTrue(all(not result.applied_to_classification for result in lap.passing_outcomes))
        self.assertEqual([car.car_id for car in lap.ending_classification.ordered_cars], ['first', 'second', 'third'])
        self.assertTrue(any(t.point_adjustment + t.finishing_obstruction > 0 for t in lap.interaction_timings))
        self.assert_consistent(env, lap)

    def test_no_opportunity_has_no_battle_cost_but_still_preserves_order(self):
        env = environment(pace=(0, -1, -2), track_interactions=replace(
            TrackInteractionParameters.balanced(), passing_opportunity_quality=0))
        lap = step(env)
        self.assertTrue(all(item.branch is PassBranch.NOT_ELIGIBLE for item in lap.passing_outcomes))
        self.assertEqual(lap.for_car('first').record.time_breakdown.passing_timing_adjustment, 0)
        self.assertEqual([car.car_id for car in lap.ending_classification.ordered_cars], ['first', 'second', 'third'])

    def test_pit_changes_position_without_an_on_track_pass(self):
        env = environment(offsets=(0, .25, .4))
        lap = step(env, first=Pit('M1'))
        self.assertEqual(lap.for_car('first').record.pit_loss, 5)
        self.assertEqual(lap.for_car('first').record.resulting_state.current_tire.set_id, 'M1')
        self.assertNotEqual(lap.ending_classification.ordered_cars[0].car_id, 'first')
        self.assertTrue(all(not item.applied_to_classification or 'first' not in (item.attacker_id, item.defender_id)
                            for item in lap.passing_outcomes))

    def test_background_time_is_charged_once_and_stream_is_independent(self):
        results = []
        for delay in (0, .8):
            env = environment(background_traffic=BackgroundTrafficParameters(True, 1, delay, 17))
            step(env, **{car.car_id: Pit('M1') for car in env.entries})
            results.append(step(env))
        for car in ('first', 'second', 'third'):
            self.assertAlmostEqual(results[1].for_car(car).record.total_time - results[0].for_car(car).record.total_time, .8)
            self.assertEqual(results[1].for_car(car).record.wear_increment_units, results[0].for_car(car).record.wear_increment_units)
            self.assertEqual(results[1].for_car(car).record.time_breakdown.background_traffic_loss, .8)

    def test_defending_loss_is_not_applied_to_a_success_or_ineligible_pair(self):
        expensive = replace(TrackInteractionParameters.balanced(), defending_time_loss=50)
        for pace, parameters in (((0, -1, 0), PassingParameters(PassingMode.DETERMINISTIC)),
                                 ((0, 0, 0), PassingParameters(PassingMode.DETERMINISTIC))):
            default = step(environment(offsets=(0, 1, 4) if pace == (0, 0, 0) else (0, .25, 4), pace=pace, passing=parameters))
            changed = step(environment(offsets=(0, 1, 4) if pace == (0, 0, 0) else (0, .25, 4), pace=pace,
                                       passing=parameters, track_interactions=expensive))
            self.assertEqual(default.car_results, changed.car_results)

    def test_defending_parameters_validate_and_changed_wear_is_not_an_extra_battle_cost(self):
        for bad in (-.1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                replace(TrackInteractionParameters.balanced(), defending_time_loss=bad)
        with self.assertRaises(TypeError):
            PassingParameters(resolve_three_car_interactions='yes')
        lap = step(environment())
        for timing in lap.interaction_timings:
            expected = round(100 * (1 + .1 * (.6 * timing.pre_following.strength + .4 * timing.post_following.strength)))
            self.assertEqual(timing.wear_increment_units, expected)

    def test_controlled_and_disabled_cases_keep_existing_behavior(self):
        disabled = step(environment(passing=PassingParameters()))
        self.assertEqual(disabled.interaction_timings, ())
        self.assertEqual(disabled.passing_outcomes, ())
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            lap = step(environment(race_control_events=(RaceControlEvent(1, state, 1),)))
            self.assertEqual(lap.interaction_timings, ())
            self.assertTrue(all(not item.applied_to_classification for item in lap.passing_outcomes))

    def test_reset_rejected_action_and_entry_order_preserve_replay(self):
        env = environment(offsets=(0, .25, .4), passing=PassingParameters(PassingMode.STOCHASTIC, seed=2))
        with self.assertRaises(ValueError):
            step(env, second=Pit('H1'))
        histories = []
        for _ in range(2):
            env.reset({car.car_id: SelectStartingTire('H1') for car in env.entries})
            for _ in range(3):
                lap = step(env)
                self.assert_consistent(env, lap)
            result = env.result()
            self.assertTrue(all(car.legal_finish for _, car in result.cars))
            histories.append(result)
        self.assertEqual(histories[0], histories[1])
        reversed_env = MultiCarRaceEnvironment(env.config, tuple(reversed(env.entries)))
        reversed_env.reset({car.car_id: SelectStartingTire('H1') for car in env.entries})
        initial = step(reversed_env)
        self.assertEqual(initial.passing_outcomes, histories[0].shared_lap_history[0].passing_outcomes)
        self.assertEqual(initial.ending_classification, histories[0].shared_lap_history[0].ending_classification)

    def test_one_front_failure_does_not_prevent_a_new_battle_next_lap(self):
        env = environment(pace=(0, -.2, 0))
        first = step(env)
        second = step(env)
        self.assertTrue(first.passing_outcomes[0].applied_to_classification)
        self.assertTrue(second.passing_outcomes[0].applied_to_classification)

    def test_varied_gaps_pace_and_passing_points_preserve_field_invariants(self):
        rng = random.Random(87)
        for seed in range(40):
            offsets = (0, rng.uniform(0, 2), rng.uniform(3, 6))
            pace = tuple(rng.uniform(-3, 3) for _ in range(3))
            env = environment(offsets=offsets, pace=pace,
                passing=PassingParameters(PassingMode.STOCHASTIC, seed=seed),
                track_interactions=replace(TrackInteractionParameters.balanced(),
                    primary_overtake_point_fraction=(0, .5, .9, 1)[seed % 4]))
            for _ in range(3):
                lap = step(env)
                self.assert_consistent(env, lap)
                self.assertEqual(sum(item.applied_to_classification for item in lap.passing_outcomes) <= 1, True)
                actual_order = tuple(car.car_id for car in lap.ending_classification.ordered_cars)
                expected = [car.car_id for car in lap.starting_classification.ordered_cars]
                for item in lap.passing_outcomes:
                    if item.applied_to_classification and item.branch is PassBranch.PASS:
                        left, right = expected.index(item.attacker_id), expected.index(item.defender_id)
                        expected[left], expected[right] = expected[right], expected[left]
                self.assertEqual(actual_order, tuple(expected))
            self.assertTrue(all(car.legal_finish for _, car in env.result().cars))
