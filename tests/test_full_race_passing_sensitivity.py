"""Synthetic profile directionality, reference weighting, and matched execution."""

import unittest
from dataclasses import replace

from full_race.models import PassingMode, PassingParameters, TrackInteractionParameters
from full_race.passing import PassExclusion
from full_race.passing_sensitivity import (
    PROFILES, band_label, evaluate_probability, execute_case, expected_eligible_rate,
    format_sensitivity_report, probability_sweeps, reference_grid,
)


class PassingSensitivityTests(unittest.TestCase):
    def setUp(self):
        self.track = TrackInteractionParameters.balanced()
        self.parameters = PassingParameters(PassingMode.STOCHASTIC)

    def test_profile_comparison_matches_authoritative_execution_and_matched_draws(self):
        pure = {label: evaluate_probability(track, self.parameters) for label, track in PROFILES}
        self.assertAlmostEqual(pure['Defender-friendly'].probability, .20, delta=.005)
        self.assertGreater(pure['Attacker-friendly'].probability, pure['Balanced'].probability)
        self.assertGreater(pure['Balanced'].probability, pure['Defender-friendly'].probability)
        for seed in (2, 4, 31):
            runs = [execute_case(label, track, seed) for label, track in PROFILES]
            self.assertEqual(len({run.draw for run in runs}), 1)
            for run in runs:
                self.assertAlmostEqual(run.probability, pure[run.label].probability)
                self.assertTrue(run.replay_verified)
            # Same seeded draw, differing probabilities: conclusions come from P,
            # not an assumption that every attacker-friendly sample must succeed.
            if seed == 2:
                self.assertTrue(all(run.branch == 'NO_PASS' for run in runs))
            elif seed == 4:
                self.assertEqual([run.branch for run in runs], ['PASS', 'PASS', 'NO_PASS'])
            else:
                self.assertTrue(all(run.branch == 'PASS' for run in runs))

    def test_reference_grid_uses_explicit_equal_weights_and_excludes_ineligible_cases(self):
        cases = reference_grid(self.track, self.parameters)
        self.assertEqual(len(cases), 9)
        self.assertTrue(all(case.eligible for case in cases))
        expected = sum(case.probability for case in cases) / 9
        self.assertAlmostEqual(expected_eligible_rate(cases), expected)
        excluded = evaluate_probability(self.track, self.parameters, gap=.6)
        self.assertAlmostEqual(expected_eligible_rate(cases + (excluded,)), expected)
        with self.assertRaises(ValueError):
            expected_eligible_rate((excluded,))
        with self.assertRaisesRegex(ValueError, 'stochastic'):
            reference_grid(self.track, PassingParameters(PassingMode.DETERMINISTIC))

    def test_reference_band_is_a_label_not_a_probability_clamp(self):
        self.assertEqual(band_label(.1), 'below reference')
        for value in (.3, .4, .5):
            self.assertEqual(band_label(value), 'within reference')
        self.assertEqual(band_label(.9), 'above reference')
        strong = evaluate_probability(self.track, self.parameters, pace_advantage=.8)
        weak = evaluate_probability(self.track, self.parameters, pace_advantage=-.2)
        self.assertGreater(strong.probability, .5)
        self.assertLess(weak.probability, .3)
        for invalid in (-1, 2, float('nan')):
            with self.assertRaises(ValueError):
                band_label(invalid)

    def test_gap_and_pace_directionality_and_eligibility_boundary(self):
        gaps = [evaluate_probability(self.track, self.parameters, gap=gap) for gap in (.1, .25, .4, .5)]
        self.assertTrue(all(left.probability > right.probability for left, right in zip(gaps, gaps[1:])))
        outside = evaluate_probability(self.track, self.parameters, gap=.500001)
        self.assertEqual(outside.exclusion, PassExclusion.OUTSIDE_RANGE)
        self.assertEqual(outside.probability, 0)
        pace = [evaluate_probability(self.track, self.parameters, pace_advantage=value).probability
                for value in (-.2, 0, .2, .4, .8)]
        self.assertTrue(all(left < right for left, right in zip(pace, pace[1:])))

    def test_difficulty_is_varied_without_changing_other_track_factors(self):
        cases = [evaluate_probability(replace(self.track, overtaking_difficulty=value), self.parameters)
                 for value in (0, .25, .5, .75, 1)]
        self.assertTrue(all(left.probability > right.probability for left, right in zip(cases, cases[1:])))
        self.assertEqual(len({case.score.dirty_air_loss for case in cases}), 1)
        self.assertEqual(len({case.score.close_range_benefit for case in cases}), 1)
        self.assertEqual(len({case.score.clean_air_advantage for case in cases}), 1)

    def test_scale_moves_positive_and_negative_scores_toward_half(self):
        for advantage in (.2, .4):
            probabilities = [evaluate_probability(self.track, replace(self.parameters, probability_scale=scale),
                                                  pace_advantage=advantage).probability for scale in (.1, .2, .4)]
            distances = [abs(probability - .5) for probability in probabilities]
            self.assertGreater(distances[0], distances[1])
            self.assertGreater(distances[1], distances[2])
            self.assertEqual(probabilities[0] > .5, advantage == .4)

    def test_passing_point_changes_gap_without_changing_chance(self):
        cases = [execute_case('point', replace(self.track, primary_overtake_point_fraction=point))
                 for point in (.5, .6, .9)]
        self.assertEqual(len({case.probability for case in cases}), 1)
        self.assertTrue(all(case.branch == 'PASS' and case.replay_verified for case in cases))
        for case, expected in zip(cases, (.36, .328, .232)):
            self.assertAlmostEqual(case.finishing_gap, expected)

    def test_equal_battle_costs_help_third_car_without_changing_probability(self):
        cases = [execute_case('loss', replace(self.track, failed_attack_time_loss=loss, defending_time_loss=loss), seed=2)
                 for loss in (0, .05, .1, .2)]
        baseline = cases[0]
        for loss, case in zip((0, .05, .1, .2), cases):
            self.assertEqual(case.probability, baseline.probability)
            self.assertEqual(case.branch, 'NO_PASS')
            self.assertAlmostEqual(case.first_lap_time - baseline.first_lap_time, loss)
            self.assertAlmostEqual(case.second_lap_time - baseline.second_lap_time, loss)
            self.assertAlmostEqual(case.third_gap_to_leader, baseline.third_gap_to_leader - loss)
            self.assertEqual(case.third_lap_time, baseline.third_lap_time)
            self.assertTrue(case.replay_verified)

    def test_report_is_reproducible_labels_assumptions_and_preserves_defaults(self):
        before = (self.track, self.parameters)
        first = format_sensitivity_report()
        second = format_sensitivity_report()
        self.assertEqual(first, second)
        self.assertIn('not observed race success rates', first)
        self.assertIn('No automatic tuning to this small grid', first)
        self.assertIn('ALREADY_BATTLED', first)
        self.assertEqual((self.track, self.parameters), before)
        self.assertEqual(TrackInteractionParameters.balanced(), self.track)
        self.assertEqual(PassingParameters(PassingMode.STOCHASTIC), self.parameters)
        self.assertEqual(len(probability_sweeps()), 4)
