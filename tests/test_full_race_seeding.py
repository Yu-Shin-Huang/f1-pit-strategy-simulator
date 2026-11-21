"""Master-seed compatibility, independence, and complete race reproducibility."""

from dataclasses import replace
import random
import unittest

from full_race.game_team_examples import game_team_config, run_game_teams
from full_race.seed_examples import seeded_example_config
from full_race.seeding import derive_seed, seed_metadata
from full_race.passing_report import validate_passing_probabilities, verify_passing_replay
from full_race.models import SelectStartingTire


class SeedingTests(unittest.TestCase):
    def test_validation(self):
        for value in (True, 1.5, "42"):
            with self.assertRaises(TypeError):
                derive_seed(value, "passing")
        with self.assertRaises(ValueError):
            replace(game_team_config(), race_seed=42)

    def test_explicit_compatibility(self):
        seeds = seed_metadata(game_team_config())
        self.assertIsNone(seeds.race_seed)
        self.assertEqual((seeds.race_control, seeds.passing, seeds.background_traffic), (0, 4, 17))

    def test_named_streams_are_independent(self):
        baseline = derive_seed(42, "passing")
        derive_seed(42, "future_crashes")
        self.assertEqual(baseline, derive_seed(42, "passing"))
        passing = random.Random(baseline)
        traffic = random.Random(derive_seed(42, "background_traffic"))
        control = random.Random(derive_seed(42, "race_control"))
        for _ in range(20):
            passing.random()
        self.assertEqual(traffic.random(), random.Random(derive_seed(42, "background_traffic")).random())
        self.assertEqual(control.random(), random.Random(derive_seed(42, "race_control")).random())
        self.assertNotEqual(baseline, derive_seed(43, "passing"))

    def test_fresh_team_races_repeat(self):
        config = seeded_example_config(42)
        _, environment, teams, result = run_game_teams(config=config)
        _, other_environment, other_teams, other_result = run_game_teams(config=config)
        self.assertEqual(result, other_result)
        self.assertEqual(environment.history, other_environment.history)
        self.assertEqual(tuple(team.payoff_history for team in teams),
                         tuple(team.payoff_history for team in other_teams))
        race = result.environment_result
        self.assertEqual(race.seeds, seed_metadata(config))
        for _, car in race.cars:
            self.assertEqual(car.seeds, race.seeds)
        for lap in environment.history:
            validate_passing_probabilities(config, lap)
        starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
        self.assertTrue(verify_passing_replay(config, environment.entries, starts,
                                            environment.history).complete_race)
