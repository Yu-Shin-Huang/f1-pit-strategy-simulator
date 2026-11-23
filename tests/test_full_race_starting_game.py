from dataclasses import replace
import unittest

from full_race.game_team_examples import game_team_config
from full_race.starting_game import (starting_plans, reactive_start, solve_starting_game,
                                     resolve_starting_rows, StartingGameRow)


class StartingGameTests(unittest.TestCase):
    def test_all_profiles_and_unilateral_equilibrium(self):
        analysis = solve_starting_game(game_team_config(4), (('a', 0), ('b', .25), ('c', .4)))
        self.assertEqual(len(analysis.rows), 27)
        self.assertEqual(len({row.starts for row in analysis.rows}), 27)
        self.assertTrue(analysis.equilibria)
        lookup = {row.starts: row.costs for row in analysis.rows}
        for equilibrium in analysis.equilibria:
            for i in range(3):
                for row in analysis.rows:
                    if all(row.starts[j] == equilibrium[j] for j in range(3) if j != i):
                        self.assertGreaterEqual(row.costs[i], lookup[equilibrium][i])

    def test_no_pure_equilibrium_is_explicit(self):
        rows = tuple(StartingGameRow((a, b), ((0 if a == b else 1, 10),
                                            (1 if a == b else 0, 10)))
                     for a in ('S', 'M') for b in ('S', 'M'))
        analysis = resolve_starting_rows(('a', 'b'), rows)
        self.assertFalse(analysis.equilibria)
        self.assertIn('NOT Nash', analysis.method)

    def test_reactive_threshold_seed_and_diversity(self):
        plans = starting_plans(game_team_config(4), None)
        fastest = plans[0].predicted_total_time
        synthetic = tuple(replace(plan, predicted_total_time=fastest+gap)
                          for plan, gap in zip(plans, (0, 1.5, 4)))
        seen = set()
        for seed in range(20):
            chosen, eligible, stream = reactive_start(synthetic, seed, 'a', 2)
            self.assertEqual(len(eligible), 2)
            self.assertEqual((chosen, eligible, stream), reactive_start(synthetic, seed, 'a', 2))
            seen.add(chosen.starting_tire_set_id)
        self.assertEqual(len(seen), 2)
        self.assertEqual(len(reactive_start(synthetic, 1, 'a', 5)[1]), 3)
        with self.assertRaises(ValueError):
            reactive_start(plans, 0, 'a', -1)


if __name__ == '__main__':
    unittest.main()
