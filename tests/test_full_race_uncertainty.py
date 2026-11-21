from dataclasses import replace, fields
import unittest

from full_race.uncertainty import PhysicsUncertaintyParameters, sample_physics
from full_race.seeding import seed_metadata
from full_race.seed_examples import seeded_example_config
from full_race.uncertainty_examples import uncertain_config
from full_race.models import CarPerformanceParameters, SelectStartingTire
from full_race.environment import FullRaceEnvironment
from full_race.game_team_examples import run_game_teams
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.passing_report import verify_passing_replay


class UncertaintyTests(unittest.TestCase):
    def test_range_validation(self):
        for kwargs in ({'degradation_range': (0, 1)}, {'warmup_range': (2, 1)},
                       {'pace_offset_range': (float('nan'), 1)}, {'pace_offset_range': (0,)},
                       {'enabled': 1}):
            with self.assertRaises((TypeError, ValueError)):
                PhysicsUncertaintyParameters(**kwargs)

    def test_sampling_bounds_identity_and_composition(self):
        params = PhysicsUncertaintyParameters(enabled=True)
        for seed in range(50):
            sample = sample_physics(params, seed, 'one')
            self.assertEqual(sample, sample_physics(params, seed, 'one'))
            self.assertTrue(.95 <= sample.degradation_multiplier <= 1.05)
            self.assertTrue(.9 <= sample.warmup_multiplier <= 1.1)
            self.assertTrue(-.1 <= sample.pace_offset <= .1)
        self.assertNotEqual(sample_physics(params, 42, 'one'), sample_physics(params, 42, 'two'))
        nominal = CarPerformanceParameters(.2, 1.2, .8)
        actual = sample.apply(nominal)
        self.assertAlmostEqual(actual.degradation_multiplier, 1.2 * sample.degradation_multiplier)
        self.assertAlmostEqual(actual.warmup_multiplier, .8 * sample.warmup_multiplier)
        self.assertAlmostEqual(actual.clean_air_pace_offset, .2 + sample.pace_offset)

    def test_existing_stream_seeds_unchanged(self):
        base, uncertain = seeded_example_config(42), uncertain_config(42)
        self.assertEqual(seed_metadata(base), seed_metadata(uncertain))
        self.assertIsNone(sample_physics(base.physics_uncertainty, 42, 'one'))

    def test_single_car_physics_and_wear(self):
        base = seeded_example_config(42)
        params = PhysicsUncertaintyParameters(True, (1.05, 1.05), (1.1, 1.1), (.1, .1))
        config = replace(base, physics_uncertainty=params)
        plan = recover_all_plans(FullRaceOptimizer(base)).plans[0]
        nominal, actual = FullRaceEnvironment(base), FullRaceEnvironment(config)
        start = SelectStartingTire(plan.starting_tire_set_id)
        nominal.reset(start)
        actual.reset(start)
        for lap in plan.laps:
            first, second = nominal.step(lap.action).completed_lap, actual.step(lap.action).completed_lap
            self.assertEqual(first.resulting_state, second.resulting_state)
            self.assertEqual(first.wear_increment_units, second.wear_increment_units)
            self.assertAlmostEqual(second.time_breakdown.degradation_loss, first.time_breakdown.degradation_loss * 1.05)
            self.assertAlmostEqual(second.time_breakdown.warmup_loss, first.time_breakdown.warmup_loss * 1.1)
            self.assertAlmostEqual(second.time_breakdown.car_pace_offset, first.time_breakdown.car_pace_offset + .1)
        self.assertEqual(actual.history[0].time_breakdown.warmup_loss, 0)
        self.assertTrue(any(record.time_breakdown.warmup_loss > 0 for record in actual.history))
        self.assertIsNotNone(actual.result().physics_sample)
        actual.reset(start)
        self.assertEqual(actual.observe().effective_wear_units, nominal.history[0].effective_wear_units_at_start)

    def test_disabled_ranges_do_not_change_race(self):
        base = seeded_example_config(42)
        other = replace(base, physics_uncertainty=PhysicsUncertaintyParameters(False, (2, 3), (2, 3), (1, 2)))
        *_, first = run_game_teams(config=base)
        *_, second = run_game_teams(config=other)
        self.assertEqual(first, second)

    def test_team_replay_and_private_samples(self):
        config = uncertain_config(42)
        _, environment, teams, result = run_game_teams(config=config)
        _, _, other_teams, other_result = run_game_teams(config=config)
        self.assertEqual(result, other_result)
        self.assertEqual(tuple(team.payoff_history for team in teams), tuple(team.payoff_history for team in other_teams))
        self.assertEqual(len(result.environment_result.physics_samples), 3)
        for team in teams:
            self.assertEqual(team._evaluator.performances[team.car_id], team.plan.car_performance)
            view = environment.observe().for_car(team.car_id)
            self.assertNotIn('physics_sample', {field.name for field in fields(view.own)})
        first_lap = environment.history[0]
        for selected in first_lap.passing_outcomes:
            if selected.assessment.eligible:
                actual_advantage = (first_lap.for_car(selected.defender_id).record.time_breakdown.clean_air_time
                                    - first_lap.for_car(selected.attacker_id).record.time_breakdown.clean_air_time)
                self.assertAlmostEqual(selected.assessment.score.clean_air_advantage, actual_advantage)
        starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
        self.assertTrue(verify_passing_replay(config, environment.entries, starts, environment.history).complete_race)
