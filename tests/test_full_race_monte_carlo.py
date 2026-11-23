from collections import Counter
from dataclasses import replace
import unittest
from unittest.mock import patch

from full_race.monte_carlo import (BatchExperiment, MIXED_ASSIGNMENTS, default_experiment,
                                  run_batch, format_batch)
from full_race.models import CarPerformanceParameters
from full_race.retirement import RetirementRisk
from full_race.uncertainty import PhysicsUncertaintyParameters


class MonteCarloTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.experiment = default_experiment((0, 1), laps=3)
        cls.batch = run_batch(cls.experiment)

    def test_rotation_and_reproducibility(self):
        self.assertEqual(len(self.batch.races), 12)
        self.assertFalse(self.batch.failures)
        self.assertEqual(self.batch, run_batch(self.experiment))
        for index in range(3):
            self.assertEqual(Counter(assignment[index] for assignment in MIXED_ASSIGNMENTS),
                             {'game': 2, 'fixed': 2, 'reactive': 2})
        for race in self.batch.races:
            self.assertTrue(race.replay_verified)
            self.assertEqual(len(race.lap_history), 3)
            self.assertEqual(len(race.starting_tires), 3)
            self.assertTrue(race.starting_analyses)
            self.assertEqual(race.result.environment_result.seeds.race_seed, race.seed)

    def test_metrics_match_records(self):
        summaries = self.batch.summarize()
        self.assertEqual(sum(item.starts for item in summaries), 36)
        self.assertEqual(sum(item.wins for item in summaries), 12)
        for summary in summaries:
            positions, times, wins = [], [], 0
            for race in self.batch.races:
                for entry, kind in zip(race.entries, race.assignment):
                    if kind == summary.controller:
                        result = race.result.environment_result
                        position = result.final_classification.for_car(entry.car_id).position
                        positions.append(position)
                        times.append(result.for_car(entry.car_id).total_time)
                        wins += position == 1
            self.assertEqual(summary.starts, len(positions))
            self.assertEqual(summary.wins, wins)
            self.assertAlmostEqual(summary.average_position, sum(positions)/len(positions))
            self.assertAlmostEqual(summary.average_finishing_time, sum(times)/len(times))

    def test_all_dnf_and_no_later_decisions(self):
        base = default_experiment((2,), laps=3)
        entries = tuple(replace(entry, retirement_risk=RetirementRisk(1)) for entry in base.entries)
        batch = run_batch(replace(base, entries=entries, assignments=(('game', 'fixed', 'reactive'),)))
        self.assertFalse(batch.failures)
        self.assertEqual(batch.all_dnf_races, 1)
        self.assertEqual(sum(item.wins for item in batch.summarize()), 0)
        self.assertEqual(sum(item.dnfs for item in batch.summarize()), 3)
        for item in batch.summarize():
            self.assertIsNone(item.average_finishing_time)
        self.assertTrue(all(record.lap in (None, 1) for record in batch.races[0].decision_log))
        self.assertTrue(batch.races[0].replay_verified)

    def test_robustness_samples_matched_across_assignments(self):
        base = default_experiment((3,), laps=3)
        config = replace(base.config, physics_uncertainty=PhysicsUncertaintyParameters(True))
        batch = run_batch(replace(base, config=config, assignments=MIXED_ASSIGNMENTS[:2]))
        self.assertFalse(batch.failures)
        first, second = batch.races
        self.assertEqual(first.result.environment_result.physics_samples,
                         second.result.environment_result.physics_samples)
        self.assertEqual(tuple(lap.car_results[0].record.race_control_state for lap in first.lap_history),
                         tuple(lap.car_results[0].record.race_control_state for lap in second.lap_history))

    def test_homogeneous_matchups(self):
        base = default_experiment((0,), laps=3)
        batch = run_batch(replace(base, assignments=tuple((kind,)*3 for kind in ('game', 'fixed', 'reactive'))))
        self.assertFalse(batch.failures)
        self.assertEqual([item.starts for item in batch.summarize()], [3, 3, 3])

    def test_failed_runs_are_retained(self):
        base = replace(default_experiment((0,), laps=3), assignments=MIXED_ASSIGNMENTS[:1])
        with patch('full_race.monte_carlo.GameTheoryTeamController.choose_pit', side_effect=RuntimeError('deliberate failure')):
            batch = run_batch(base)
        self.assertEqual(len(batch.failures), 1)
        self.assertIn('deliberate failure', batch.failures[0].error)
        self.assertEqual(sum(item.starts for item in batch.summarize()), 0)
        self.assertIn('failures: 1', format_batch(batch))
        self.assertTrue(batch.failures[0].starting_tires)

    def test_invalid_experiments(self):
        base = default_experiment((0,), laps=3)
        for kwargs in ({'seeds': ()}, {'seeds': (0, 0)}, {'seeds': (True,)},
                       {'assignments': (('unknown',)*3,)}, {'entries': base.entries[:2]}):
            with self.assertRaises((ValueError, TypeError)):
                replace(base, **kwargs)
        entries = (replace(base.entries[0], performance=CarPerformanceParameters(.1)),) + base.entries[1:]
        with self.assertRaises(ValueError):
            replace(base, entries=entries)
