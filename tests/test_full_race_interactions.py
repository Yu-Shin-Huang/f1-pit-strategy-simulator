"""Phase 5.2 snapshot, timing, wear, and compatibility verification."""

import unittest
from dataclasses import replace

from full_race.environment import FullRaceEnvironment
from full_race.interactions import calculate_following_effect
from full_race.models import (
    DriverPaceMode, Pit, RaceControlEvent, RaceControlState,
    SelectStartingTire, StayOut, TrackInteractionParameters,
    standard_pace_mode_models,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.terminal import validate_state_consistency
from tests.test_full_race_solver import tied_three_lap_config


class FollowingTests(unittest.TestCase):
    def make_environment(self, gap=1.0, **changes):
        config = replace(
            tied_three_lap_config(),
            track_interactions=TrackInteractionParameters.balanced(), **changes,
        )
        # Entry order deliberately differs from track order.
        entries = (
            CarEntry("third", "Third Car", initial_time_offset=gap + 0.5),
            CarEntry("first", "First Car"),
            CarEntry("second", "Second Car", initial_time_offset=gap),
        )
        env = MultiCarRaceEnvironment(config, entries)
        env.reset({entry.car_id: SelectStartingTire("H1") for entry in entries})
        return env

    def step(self, env, action=None):
        return env.step({entry.car_id: action or StayOut() for entry in env.entries})

    def test_thresholds_and_continuous_strength(self):
        for gap, strength in ((3, 0), (2, 0), (1.5, .25), (1, .5), (.5, .75), (0, 1)):
            with self.subTest(gap=gap):
                effect = calculate_following_effect(
                    TrackInteractionParameters.balanced(), RaceControlState.GREEN,
                    100, "first", gap,
                )
                self.assertEqual(effect.strength, strength)
                self.assertAlmostEqual(effect.time_loss, .3 * strength)
                self.assertEqual(effect.added_wear_units, round(100 * (1 + .1 * strength)) - 100)

    def test_adjacent_snapshot_and_gap_feedback(self):
        env = self.make_environment()
        lap = self.step(env)
        first = lap.for_car("first").record
        second = lap.for_car("second").record
        third = lap.for_car("third").record
        self.assertIsNone(first.following_effect.car_ahead_id)
        self.assertEqual(first.total_time, 100)
        self.assertEqual(second.following_effect.car_ahead_id, "first")
        self.assertEqual(third.following_effect.car_ahead_id, "second")
        self.assertEqual(third.following_effect.starting_gap, .5)
        self.assertAlmostEqual(second.total_time, 100.15)
        self.assertEqual(second.wear_increment_units, 105)
        self.assertEqual(second.resulting_state.current_tire_age, 1)
        self.assertEqual(second.resulting_state.effective_wear_units, 105)
        self.assertAlmostEqual(lap.ending_classification.for_car("second").gap_to_car_ahead, 1.15)
        next_record = self.step(env).for_car("second").record
        self.assertLess(next_record.following_effect.strength, second.following_effect.strength)
        self.assertAlmostEqual(next_record.cumulative_time, 1 + second.total_time + next_record.total_time)
        self.assertAlmostEqual(next_record.total_time, next_record.time_breakdown.total_time + next_record.pit_loss)

    def test_modes_scale_wear_and_round_total_once(self):
        for mode, base in ((DriverPaceMode.NORMAL, 100), (DriverPaceMode.PUSH, 130), (DriverPaceMode.CONSERVE, 80)):
            env = self.make_environment(pace_mode_models=standard_pace_mode_models())
            record = self.step(env, StayOut(mode)).for_car("second").record
            self.assertEqual(record.wear_increment_units, round(base * 1.05))
            self.assertEqual(record.following_effect.added_wear_units, round(base * 1.05) - base)

    def test_pit_charges_old_tire_and_resets_new_tire(self):
        env = self.make_environment()
        record = self.step(env, Pit("M1")).for_car("second").record
        self.assertEqual(record.tire_set_id, "H1")
        self.assertEqual(record.wear_increment_units, 105)
        self.assertAlmostEqual(record.total_time, 105.15)
        self.assertEqual(record.resulting_state.current_tire.set_id, "M1")
        self.assertEqual(record.resulting_state.effective_wear_units, 0)
        self.assertEqual(record.resulting_state.current_tire_age, 0)

    def test_added_wear_affects_later_degradation_and_has_a_validated_bound(self):
        base = tied_three_lap_config()
        env = self.make_environment(compound_models=tuple(
            replace(model, alpha=1.0) for model in base.compound_models
        ))
        first_lap = self.step(env).for_car("second").record
        self.assertEqual(first_lap.time_breakdown.degradation_loss, 0)
        state = first_lap.resulting_state
        validate_state_consistency(env.config, state)
        with self.assertRaisesRegex(ValueError, "effective wear"):
            validate_state_consistency(env.config, replace(state, effective_wear_units=111))
        next_lap = self.step(env).for_car("second").record
        self.assertAlmostEqual(next_lap.time_breakdown.degradation_loss, 1.05)

    def test_controlled_laps_have_zero_effect_and_green_resumes(self):
        for state, wear in ((RaceControlState.VSC, 50), (RaceControlState.SAFETY_CAR, 25)):
            env = self.make_environment(race_control_events=(RaceControlEvent(1, state, 1),))
            record = self.step(env).for_car("second").record
            self.assertEqual(record.following_effect.strength, 0)
            self.assertEqual(record.following_effect.added_wear_units, 0)
            self.assertEqual(record.time_breakdown.dirty_air_loss, 0)
            self.assertEqual(record.wear_increment_units, wear)
            self.assertGreater(self.step(env).for_car("second").record.following_effect.strength, 0)

    def test_single_car_remains_clean_air_with_enabled_profile(self):
        multi = self.make_environment()
        single = FullRaceEnvironment(multi.config)
        single.reset(SelectStartingTire("H1"))
        self.assertEqual(single.step(StayOut()).completed_lap, self.step(multi).for_car("first").record)

    def test_replay_and_disabled_equivalence(self):
        for profile in (TrackInteractionParameters.balanced(), TrackInteractionParameters.disabled()):
            envs = [self.make_environment(), self.make_environment()]
            for env in envs:
                env.config = replace(env.config, track_interactions=profile)
                for action in (StayOut(), Pit("M1"), StayOut()):
                    self.step(env, action)
            self.assertEqual(envs[0].result(), envs[1].result())
            if not profile.enabled:
                single = FullRaceEnvironment(envs[0].config)
                single.reset(SelectStartingTire("H1"))
                for action in (StayOut(), Pit("M1"), StayOut()):
                    single.step(action)
                self.assertEqual(envs[0].result().for_car("first"), single.result())

    def test_illegal_joint_action_does_not_mutate_interactions(self):
        env = self.make_environment()
        before = env.state
        with self.assertRaises(ValueError):
            env.step({"first": StayOut(), "second": StayOut(), "third": Pit("H1")})
        self.assertEqual(env.state, before)
        self.assertEqual(env.history, ())

    def test_close_range_boundary_scaling_and_profile_gain(self):
        for profile in (TrackInteractionParameters.balanced(),
                        TrackInteractionParameters.attacker_friendly(),
                        TrackInteractionParameters.defender_friendly()):
            for gap, strength in ((.6, 0), (.5, 0), (.499, .002), (.25, .5), (0, 1)):
                with self.subTest(profile=profile, gap=gap):
                    effect = calculate_following_effect(profile, RaceControlState.GREEN, 100, "ahead", gap)
                    self.assertAlmostEqual(effect.close_range_strength, strength)
                    self.assertAlmostEqual(effect.close_range_time_gain, strength * profile.attack_time_gain)
        custom = replace(TrackInteractionParameters.balanced(), attack_threshold_seconds=1)
        self.assertEqual(calculate_following_effect(custom, RaceControlState.GREEN, 100, "ahead", .5).close_range_strength, .5)

    def test_close_range_combines_with_dirty_air_without_extra_wear(self):
        for mode in DriverPaceMode:
            env = self.make_environment(gap=.25, pace_mode_models=standard_pace_mode_models())
            record = self.step(env, StayOut(mode)).for_car("second").record
            base = env.config.pace_mode_model(mode)
            self.assertAlmostEqual(record.following_effect.time_loss, .2625)
            self.assertAlmostEqual(record.following_effect.close_range_time_gain, .125)
            self.assertAlmostEqual(record.time_breakdown.close_range_time_gain, .125)
            self.assertAlmostEqual(record.total_time, 100 + base.lap_time_adjustment + .2625 - .125)
            self.assertEqual(record.wear_increment_units, round(base.wear_increment_units * 1.0875))
            self.assertEqual(record.resulting_state.current_tire_age, 1)

    def test_close_range_disabled_controlled_and_leader_exclusions(self):
        for state in RaceControlState:
            for profile in (TrackInteractionParameters.disabled(), TrackInteractionParameters.balanced()):
                effect = calculate_following_effect(profile, state, 100, "ahead", .1)
                expected = .2 if profile.enabled and state is RaceControlState.GREEN else 0
                self.assertAlmostEqual(effect.close_range_time_gain, expected)
                leader = calculate_following_effect(profile, state, 100)
                self.assertEqual(leader.close_range_time_gain, 0)

    def test_close_range_uses_snapshot_and_whole_pit_lap(self):
        env = self.make_environment(gap=.25)
        lap = env.step({"first": Pit("M1"), "second": Pit("M1"), "third": StayOut()})
        second = lap.for_car("second").record
        third = lap.for_car("third").record
        self.assertEqual(second.following_effect.car_ahead_id, "first")
        self.assertAlmostEqual(second.total_time, 105.1375)
        self.assertEqual(second.resulting_state.effective_wear_units, 0)
        self.assertEqual(third.following_effect.car_ahead_id, "second")
        self.assertEqual(third.following_effect.close_range_time_gain, 0)
