from dataclasses import replace
import math
import unittest
from full_race.compact_solver import CompactGreenSolver
from full_race.solver import FullRaceStrategySolver, FixedPitScheduleStrategySolver
from full_race.game_team_examples import game_team_config
from full_race.models import (CarPerformanceParameters, SelectStartingTire, StayOut,
                              DriverPaceMode, RaceControlStatus, RaceControlMode)
from full_race.transitions import transition
from full_race.models import create_initial_state
from full_race.monte_carlo import default_experiment, run_batch
from full_race.evaluation_report import (distribution, bootstrap_cluster_mean, observed_coverage,
                                         batch_statistics, audit_race, format_detailed_race,
                                         save_batch_evidence,load_batch_evidence)


class CompactSolverTests(unittest.TestCase):
    def test_matches_reference_and_fixed_schedule(self):
        config = game_team_config(5)
        performance = CarPerformanceParameters(.1, 1.03, .9)
        reference = FullRaceStrategySolver(config, performance)
        compact = CompactGreenSolver(config, performance)
        for tire in config.tire_sets:
            state = create_initial_state(config, SelectStartingTire(tire.set_id))
            for mode in (DriverPaceMode.NORMAL, DriverPaceMode.CONSERVE, DriverPaceMode.PUSH):
                advanced = transition(config, state, StayOut(mode), performance).next_state
                for candidate in (state,advanced):
                    value,action = compact.solve_state(candidate)
                    expected = reference.solve_state(candidate)
                    self.assertAlmostEqual(value,expected.remaining_time)
                    self.assertEqual(action,expected.best_action)
            destination = next(other for other in config.tire_sets if other.compound!=tire.compound)
            schedule = ((2,destination.set_id),)
            expected = FixedPitScheduleStrategySolver(config,schedule,performance).solve_state(state)
            actual = CompactGreenSolver(config,performance,dict(schedule)).solve_state(state)
            self.assertAlmostEqual(actual[0],expected.remaining_time)
            self.assertEqual(actual[1],expected.best_action)

    def test_budget_changes_beliefs_not_actual_events(self):
        from full_race.race_control import RaceControlDirector
        from full_race.race_control_strategy import RaceControlContinuationSolver
        config = default_experiment((42,),3).config
        limited = replace(config, markov_forecast_laps=1)
        first,second = RaceControlDirector(config),RaceControlDirector(limited)
        self.assertEqual(first.reset(),second.reset())
        for _ in range(10):
            self.assertEqual(first.advance_after_lap(),second.advance_after_lap())
        state = create_initial_state(config,SelectStartingTire('M1'))
        value = RaceControlContinuationSolver(limited).solve_state(state,RaceControlStatus()).expected_remaining_time
        self.assertTrue(math.isfinite(value))
        certain=replace(limited,markov_race_control=replace(limited.markov_race_control,
                         green_to_vsc=1,green_to_safety_car=0))
        short=replace(certain,markov_forecast_laps=0)
        future=RaceControlContinuationSolver(certain).solve_state(state,RaceControlStatus()).expected_remaining_time
        no_future=RaceControlContinuationSolver(short).solve_state(state,RaceControlStatus()).expected_remaining_time
        self.assertGreater(future,no_future)


class EvaluationReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = run_batch(replace(default_experiment((0,1),3), assignments=(('game','fixed','reactive'),)))

    def test_audit_coverage_and_statistics(self):
        self.assertFalse(self.batch.failures)
        for race in self.batch.races:
            self.assertTrue(audit_race(race))
            self.assertIn('## Lap 3:',format_detailed_race(race))
        coverage = observed_coverage(self.batch)
        self.assertEqual(coverage['counts']['car_laps'],18)
        report = batch_statistics(self.batch,repetitions=100)
        self.assertEqual(report['inference_seed_groups'],2)
        for basic in self.batch.summarize():
            self.assertAlmostEqual(report['controllers'][basic.controller]['position']['mean'],basic.average_position)

    def test_distribution_and_cluster_boundaries(self):
        self.assertEqual(distribution(())['n'],0)
        self.assertEqual(distribution((1,2,3))['variance'],1)
        self.assertEqual(distribution((1,2,3))['median'],2)
        self.assertIsNone(bootstrap_cluster_mean({42:1}))
        self.assertEqual(bootstrap_cluster_mean({0:2,1:2},100),(2,2))
        with self.assertRaises(ValueError):
            distribution((math.inf,))

    def test_corrupted_timing_rejected(self):
        race = self.batch.races[0]
        lap = race.lap_history[0]
        car = lap.car_results[0]
        corrupted = replace(car,record=replace(car.record,total_time=car.record.total_time+1))
        modified_lap = replace(lap,car_results=(corrupted,)+lap.car_results[1:])
        with self.assertRaisesRegex(ValueError,'timing'):
            audit_race(replace(race,lap_history=(modified_lap,)+race.lap_history[1:]))

    def test_saved_evidence_roundtrip(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory(dir='.') as directory:
            save_batch_evidence(self.batch,directory)
            restored=load_batch_evidence(Path(directory)/'races.json.gz')
            self.assertEqual(restored,self.batch)
            for race in restored.races:
                self.assertTrue(audit_race(race))

    def test_age_key_and_thirteen_lap_kernel(self):
        config=game_team_config(13)
        performance=CarPerformanceParameters()
        state=create_initial_state(config,SelectStartingTire('M1'))
        fast=FullRaceStrategySolver(config,performance)
        reference=FullRaceStrategySolver(config,performance)
        reference._compact=None
        actual,expected=fast.solve_state(state),reference.solve_state(state)
        self.assertAlmostEqual(actual.remaining_time,expected.remaining_time)
        self.assertEqual(actual.best_action,expected.best_action)
