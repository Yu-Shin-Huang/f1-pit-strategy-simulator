"""Phase 5.5 eligibility, scoring, sampling, and unapplied environment diagnostics."""

import unittest
from dataclasses import replace

from full_race.interactions import calculate_following_effect
from full_race.models import (
    BackgroundTrafficParameters, CarPerformanceParameters, DriverPaceMode,
    PassingMode, PassingParameters, Pit, RaceControlEvent, RaceControlState,
    SelectStartingTire, StayOut, TrackInteractionParameters,
    standard_pace_mode_models,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.passing import (
    PassBranch, PassExclusion, PassingDirector, assess_pass, passing_probability,
)
from tests.test_full_race_solver import tied_three_lap_config


class PassingMathTests(unittest.TestCase):
    def setUp(self):
        self.parameters = PassingParameters(mode=PassingMode.DETERMINISTIC)
        self.track = TrackInteractionParameters.balanced()

    def assess(self, gap=.25, advantage=0, track=None, state=RaceControlState.GREEN, **kwargs):
        track = track or self.track
        following = calculate_following_effect(track, state, 100, 'first', gap)
        return assess_pass(self.parameters, track, state, gap, advantage, following, **kwargs)

    def test_parameter_domains(self):
        for kwargs in ({'probability_scale': 0}, {'probability_scale': -1},
                       {'probability_scale': float('inf')},
                       {'score_threshold': float('nan')}, {'difficulty_weight_seconds': -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                PassingParameters(**kwargs)
        for kwargs in ({'mode': 'STOCHASTIC'}, {'seed': True}, {'seed': .3}):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                PassingParameters(**kwargs)
        with self.assertRaises(TypeError):
            replace(tied_three_lap_config(), passing='enabled')

    def test_logistic_reference_probabilities_and_extreme_scores(self):
        for score, expected in ((-.4, .119202922), (-.2, .268941421),
                                (0, .5), (.2, .731058579), (.4, .880797078)):
            self.assertAlmostEqual(passing_probability(score, self.parameters), expected)
        self.assertEqual(passing_probability(1e308, self.parameters), 1)
        self.assertEqual(passing_probability(-1e308, self.parameters), 0)
        for bad in (float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                passing_probability(bad, self.parameters)
        shifted = replace(self.parameters, score_threshold=.3, probability_scale=.4)
        self.assertEqual(passing_probability(.3, shifted), .5)
        self.assertAlmostEqual(passing_probability(.7, shifted), passing_probability(.2, self.parameters))

    def test_eligibility_boundaries_and_exclusions(self):
        for gap in (0, .25, .5):
            self.assertTrue(self.assess(gap=gap).eligible)
        self.assertEqual(self.assess(gap=.500000001).exclusion, PassExclusion.OUTSIDE_RANGE)
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            self.assertEqual(self.assess(state=state).exclusion, PassExclusion.NOT_GREEN)
        self.assertEqual(self.assess(attacker_pits=True).exclusion, PassExclusion.PITTING)
        self.assertEqual(self.assess(defender_pits=True).exclusion, PassExclusion.PITTING)
        self.assertEqual(self.assess(track=TrackInteractionParameters.disabled()).exclusion,
                         PassExclusion.INTERACTIONS_DISABLED)
        excluded = self.assess(track=replace(self.track, passing_opportunity_quality=0))
        self.assertEqual(excluded.exclusion, PassExclusion.NO_OPPORTUNITY)
        self.assertEqual(excluded.probability, 0)
        self.assertIsNone(excluded.score)
        self.parameters = PassingParameters()
        self.assertEqual(self.assess().exclusion, PassExclusion.DISABLED)

    def test_synthetic_score_components_and_track_profile_comparison(self):
        assessment = self.assess(advantage=.4)
        self.assertAlmostEqual(assessment.score.clean_air_advantage, .4)
        self.assertAlmostEqual(assessment.score.close_range_benefit, .125)
        self.assertAlmostEqual(assessment.score.dirty_air_loss, .2625)
        self.assertAlmostEqual(assessment.score.effective_difficulty, 1.1 / 3)
        self.assertAlmostEqual(assessment.score.total, .4 + .125 - .2625 - .5 * 1.1 / 3)
        attacker = self.assess(track=TrackInteractionParameters.attacker_friendly())
        defender = self.assess(track=TrackInteractionParameters.defender_friendly())
        self.assertGreater(attacker.score.total, defender.score.total)
        self.assertGreater(attacker.probability, defender.probability)
        self.assertGreater(self.assess(gap=.1).probability, self.assess(gap=.4).probability)

    def test_deterministic_threshold_is_strict_and_ignores_rng(self):
        neutral = replace(self.track, maximum_dirty_air_time_loss=0, attack_time_gain=0,
                          overtaking_difficulty=0, defending_advantage=0, passing_opportunity_quality=1)
        director = PassingDirector(self.parameters)
        tie = self.assess(advantage=0, track=neutral)
        self.assertEqual(tie.probability, .5)
        self.assertEqual(director.resolve('second', 'first', tie).branch, PassBranch.NO_PASS)
        selected = director.resolve('second', 'first', self.assess(advantage=.01, track=neutral))
        self.assertEqual(selected.branch, PassBranch.PASS)
        self.assertIsNone(selected.draw)
        self.assertFalse(selected.applied_to_classification)

    def test_stochastic_draw_mapping_and_ineligible_assessments_consume_no_draw(self):
        parameters = replace(self.parameters, mode=PassingMode.STOCHASTIC, seed=13)
        directors = [PassingDirector(parameters), PassingDirector(parameters)]
        excluded = self.assess(gap=1)
        skipped = directors[0].resolve('second', 'first', excluded)
        self.assertEqual(skipped.branch, PassBranch.NOT_ELIGIBLE)
        self.assertIsNone(skipped.draw)
        assessment = self.assess()
        outcomes = [director.resolve('second', 'first', assessment) for director in directors]
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[0].branch is PassBranch.PASS,
                         outcomes[0].draw < assessment.probability)
        # Neither outcome is guaranteed merely by meeting eligibility.
        self.assertEqual(directors[0].resolve('second', 'first', replace(assessment, probability=1)).branch,
                         PassBranch.PASS)
        self.assertEqual(directors[0].resolve('second', 'first', replace(assessment, probability=0)).branch,
                         PassBranch.NO_PASS)

    def test_invalid_gap_and_advantage_inputs(self):
        for gap in (-1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                self.assess(gap=gap)
        with self.assertRaises(ValueError):
            self.assess(advantage=float('inf'))


class PassingEnvironmentTests(unittest.TestCase):
    def environment(self, gap=.25, pace_offset=0, mode=PassingMode.STOCHASTIC, third_gap=4, **changes):
        config = replace(tied_three_lap_config(),
                         track_interactions=TrackInteractionParameters.balanced(),
                         passing=PassingParameters(mode=mode, seed=13, apply_successful_passes=False, apply_failed_passes=False),
                         pace_mode_models=standard_pace_mode_models())
        config = replace(config, **changes)
        # Historical isolated-mode regression; 5.8 has separate field tests.
        config = replace(config, passing=replace(config.passing, resolve_three_car_interactions=False))
        # Deliberately unsorted entry order: adjacency must follow classification.
        entries = (CarEntry('third', 'Third Car', initial_time_offset=third_gap),
                   CarEntry('second', 'Second Car', CarPerformanceParameters(pace_offset), gap),
                   CarEntry('first', 'First Car'))
        env = MultiCarRaceEnvironment(config, entries)
        env.reset({entry.car_id: SelectStartingTire('H1') for entry in entries})
        return env

    def actions(self, second=None, third=None):
        return {'first': StayOut(), 'second': second or StayOut(), 'third': third or StayOut()}

    def test_only_adjacent_starting_pairs_are_logged_and_outcomes_are_unapplied(self):
        env = self.environment(mode=PassingMode.DETERMINISTIC,
                               passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=-10, apply_successful_passes=False, apply_failed_passes=False))
        lap = env.step(self.actions())
        first_pair, second_pair = lap.passing_outcomes
        self.assertEqual((first_pair.attacker_id, first_pair.defender_id), ('second', 'first'))
        self.assertEqual((second_pair.attacker_id, second_pair.defender_id), ('third', 'second'))
        self.assertEqual(first_pair.branch, PassBranch.PASS)
        self.assertGreater(first_pair.assessment.starting_gap, 0)
        self.assertFalse(first_pair.applied_to_classification)
        self.assertEqual(lap.ending_classification.ordered_cars[0].car_id, 'first')
        self.assertEqual(second_pair.branch, PassBranch.NOT_ELIGIBLE)
        self.assertFalse(hasattr(lap.observation.shared, 'passing_outcomes'))

    def test_negative_raw_gap_does_not_force_a_pass_branch(self):
        env = self.environment(pace_offset=-1,
                               passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=10, apply_failed_passes=False))
        lap = env.step(self.actions())
        outcome = lap.passing_outcomes[0]
        self.assertEqual(outcome.branch, PassBranch.NO_PASS)
        # Existing timing crossover is retained until later resolution phases.
        self.assertEqual(lap.ending_classification.ordered_cars[0].car_id, 'second')
        self.assertFalse(outcome.applied_to_classification)

    def test_catching_only_becomes_eligible_on_the_following_lap(self):
        env = self.environment(gap=.8, pace_offset=-.6)
        caught = env.step(self.actions())
        self.assertEqual(caught.passing_outcomes[0].assessment.exclusion, PassExclusion.OUTSIDE_RANGE)
        self.assertAlmostEqual(caught.ending_classification.for_car('second').gap_to_car_ahead, .38)
        attempt = env.step(self.actions()).passing_outcomes[0]
        self.assertTrue(attempt.assessment.eligible)
        self.assertIsNotNone(attempt.draw)

    def test_selected_pace_tires_wear_and_warmup_enter_score_once(self):
        env = self.environment()
        config = replace(env.config, compound_models=tuple(
            replace(model, alpha=.2, warmup_profile=(.7,)) for model in env.config.compound_models
        ))
        env = self.environment(third_gap=4.75, compound_models=config.compound_models)
        # First Car stops and naturally rejoins .25 seconds behind Third Car.
        env.step({**self.actions(), 'first': Pit('M1')})
        # Defender: worn Hard + .2 degradation. Attacker: new Medium + .7 warmup - .2 Push.
        lap = env.step({**self.actions(), 'first': StayOut(DriverPaceMode.PUSH)})
        outcome = next(o for o in lap.passing_outcomes if o.attacker_id == 'first')
        self.assertAlmostEqual(outcome.assessment.score.clean_air_advantage, -.3)
        self.assertAlmostEqual(outcome.assessment.score.total,
                               -.3 + .125 - .2625 - .5 * 1.1 / 3)

    def test_pit_and_controlled_lap_exclusions(self):
        for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
            env = self.environment(race_control_events=(RaceControlEvent(1, state, 1),))
            self.assertTrue(all(o.assessment.exclusion is PassExclusion.NOT_GREEN
                                for o in env.step(self.actions()).passing_outcomes))
        for joint in (self.actions(Pit('M1')), {**self.actions(), 'first': Pit('M1')}):
            outcome = self.environment().step(joint).passing_outcomes[0]
            self.assertEqual(outcome.assessment.exclusion, PassExclusion.PITTING)
            self.assertIsNone(outcome.draw)

    def test_reset_observation_and_rejected_actions_preserve_seeded_replay(self):
        envs = [self.environment(), self.environment()]
        for _ in range(3):
            envs[0].observe()
            with self.assertRaises(ValueError):
                envs[0].step(self.actions(Pit('H1')))
        first = [env.step(self.actions()) for env in envs]
        self.assertEqual(first[0], first[1])
        envs[0].reset({entry.car_id: SelectStartingTire('H1') for entry in envs[0].entries})
        self.assertEqual(envs[0].step(self.actions()), first[0])

    def test_passing_stream_is_independent_of_background_traffic_stream(self):
        laps = []
        for seed in (1, 89):
            env = self.environment(background_traffic=BackgroundTrafficParameters(True, .3, .8, seed))
            laps.append(env.step(self.actions(third=Pit('M1'))))
        self.assertEqual(laps[0].passing_outcomes, laps[1].passing_outcomes)
        self.assertNotEqual(laps[0].for_car('third').record.sampled_traffic.draw,
                            laps[1].for_car('third').record.sampled_traffic.draw)

    def test_sampling_changes_neither_physics_nor_classification_and_default_is_disabled(self):
        envs = [self.environment(mode=mode) for mode in PassingMode]
        laps = [env.step(self.actions()) for env in envs]
        self.assertEqual(laps[0].passing_outcomes, ())
        for lap in laps[1:]:
            self.assertEqual(lap.car_results, laps[0].car_results)
            self.assertEqual(lap.ending_classification, laps[0].ending_classification)

    def test_complete_race_replays_and_each_pair_selects_only_one_branch(self):
        races = []
        for _ in range(2):
            env = self.environment(third_gap=.4)
            env.step(self.actions())
            env.step({car.car_id: Pit('M1') for car in env.entries})
            env.step(self.actions())
            result = env.result()
            self.assertTrue(all(car.legal_finish for _, car in result.cars))
            for lap in result.shared_lap_history:
                self.assertEqual(len(lap.passing_outcomes), 2)
                for outcome in lap.passing_outcomes:
                    expected = ((PassBranch.PASS, PassBranch.NO_PASS)
                                if outcome.assessment.eligible else (PassBranch.NOT_ELIGIBLE,))
                    self.assertIn(outcome.branch, expected)
                    self.assertFalse(outcome.applied_to_classification)
            races.append(result)
        self.assertEqual(races[0], races[1])
