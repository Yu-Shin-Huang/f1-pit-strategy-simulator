import unittest
from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters,
    CompoundModel,
    SelectStartingTire,
    StayOut,
    create_initial_state,
    legal_starting_actions,
    standard_pace_mode_models,
)
from full_race.plan import (
    build_plan_from_actions,
    recover_best_family_plans,
    recover_k_best_plans,
)
from full_race.validation import (
    enumerate_legal_strategies,
    validate_bellman_against_exhaustive,
)
from models import TireCompound
from tests.test_full_race_solver import tied_three_lap_config


class ExhaustiveEnumerationTests(unittest.TestCase):
    def test_illegal_terminal_paths_are_excluded(self) -> None:
        config = replace(tied_three_lap_config(), race_laps=1)
        initial = create_initial_state(config, SelectStartingTire("S1"))
        self.assertEqual(enumerate_legal_strategies(config, initial), ())

    def test_enumeration_returns_complete_exact_action_paths(self) -> None:
        config = tied_three_lap_config()
        initial = create_initial_state(config, SelectStartingTire("H1"))
        strategies = enumerate_legal_strategies(config, initial)
        self.assertTrue(strategies)
        self.assertTrue(all(len(strategy.actions) == 3 for strategy in strategies))
        best = min(strategies, key=lambda strategy: strategy.total_time)
        self.assertEqual(best.total_time, 305.0)
        self.assertEqual(best.actions[0], StayOut())

    def test_exhaustive_guard_rejects_long_races(self) -> None:
        config = replace(tied_three_lap_config(), race_laps=7)
        initial = create_initial_state(config, SelectStartingTire("S1"))
        with self.assertRaisesRegex(ValueError, "limited to 6"):
            enumerate_legal_strategies(config, initial)


class BellmanExhaustiveComparisonTests(unittest.TestCase):
    def test_bellman_matches_hand_calculated_three_lap_race(self) -> None:
        report = validate_bellman_against_exhaustive(tied_three_lap_config())
        self.assertTrue(report.matches)
        self.assertEqual(report.bellman_best_starting_tire_set_id, "H1")
        self.assertEqual(report.exhaustive_best_starting_tire_set_id, "H1")
        self.assertGreater(report.total_legal_strategies, 0)
        self.assertGreater(report.bellman_evaluated_states, 0)
        self.assertGreater(report.bellman_cache_hits, 0)

    def test_bellman_matches_every_race_length_from_three_to_six(self) -> None:
        for race_laps in range(3, 7):
            with self.subTest(race_laps=race_laps):
                config = replace(tied_three_lap_config(), race_laps=race_laps)
                report = validate_bellman_against_exhaustive(config)
                self.assertTrue(report.matches)
                self.assertEqual(
                    report.bellman_best_starting_tire_set_id,
                    report.exhaustive_best_starting_tire_set_id,
                )

    def test_bellman_matches_nontrivial_compound_physics(self) -> None:
        config = replace(
            tied_three_lap_config(),
            race_laps=6,
            compound_models=(
                CompoundModel(TireCompound.SOFT, 0.0, 0.20, 0.020, (0.2,)),
                CompoundModel(TireCompound.MEDIUM, 0.3, 0.08, 0.005, (0.5,)),
                CompoundModel(TireCompound.HARD, 0.7, 0.03, 0.001, (0.9, 0.3)),
            ),
        )
        report = validate_bellman_against_exhaustive(config)
        self.assertTrue(report.matches)
        self.assertTrue(all(result.matches for result in report.starting_tires))

    def test_non_neutral_bellman_matches_exhaustive_search(self) -> None:
        performance = CarPerformanceParameters(
            clean_air_pace_offset=-0.15,
            degradation_multiplier=1.2,
            warmup_multiplier=0.8,
        )
        report = validate_bellman_against_exhaustive(
            tied_three_lap_config(),
            car_performance=performance,
        )
        self.assertTrue(report.matches)

    def test_bellman_modes_match_exhaustive_search(self) -> None:
        config = replace(
            tied_three_lap_config(),
            pace_mode_models=standard_pace_mode_models(),
        )
        report = validate_bellman_against_exhaustive(config)
        self.assertTrue(report.matches)

    def test_validation_does_not_mutate_configuration(self) -> None:
        config = tied_three_lap_config()
        snapshot = config
        validate_bellman_against_exhaustive(config)
        self.assertEqual(config, snapshot)

    def test_k_best_conditional_paths_match_exhaustive_order(self) -> None:
        config = tied_three_lap_config()
        alternatives = recover_k_best_plans(config, k=5)
        for ranking in alternatives.plans_by_starting_tire:
            initial = create_initial_state(
                config,
                SelectStartingTire(ranking.starting_tire_set_id),
            )
            exhaustive = sorted(
                enumerate_legal_strategies(config, initial),
                key=lambda strategy: strategy.total_time,
            )[:5]
            self.assertEqual(
                tuple(
                    tuple(lap.action for lap in plan.laps)
                    for plan in ranking.plans
                ),
                tuple(strategy.actions for strategy in exhaustive),
            )
            self.assertEqual(
                tuple(plan.predicted_total_time for plan in ranking.plans),
                tuple(strategy.total_time for strategy in exhaustive),
            )

    def test_best_plan_in_every_family_matches_exhaustive_search(self) -> None:
        config = tied_three_lap_config()
        exhaustive_by_family = {}
        for starting_action in legal_starting_actions(config):
            initial = create_initial_state(config, starting_action)
            for strategy in enumerate_legal_strategies(config, initial):
                plan = build_plan_from_actions(
                    config,
                    starting_action,
                    strategy.actions,
                    predicted_total_time=strategy.total_time,
                )
                current = exhaustive_by_family.get(plan.compound_sequence)
                if current is None or plan.predicted_total_time < current.predicted_total_time:
                    exhaustive_by_family[plan.compound_sequence] = plan

        collection = recover_best_family_plans(config, k=12)
        self.assertEqual(len(collection.plans), len(exhaustive_by_family))
        for ranked in collection.plans:
            expected = exhaustive_by_family[ranked.family]
            self.assertEqual(
                tuple(lap.action for lap in ranked.plan.laps),
                tuple(lap.action for lap in expected.laps),
            )
            self.assertEqual(
                ranked.plan.predicted_total_time,
                expected.predicted_total_time,
            )


if __name__ == "__main__":
    unittest.main()
