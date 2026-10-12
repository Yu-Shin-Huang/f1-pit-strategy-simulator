import unittest
from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters,
    CompoundModel,
    RaceRules,
    TireSet,
)
from full_race.optimizer import FullRaceOptimizer, validate_phase_one_inventory
from full_race.plan import recover_all_plans
from models import TireCompound
from tests.test_full_race_solver import tied_three_lap_config


class PhaseOneInventoryTests(unittest.TestCase):
    def test_one_new_set_per_compound_is_accepted(self) -> None:
        validate_phase_one_inventory(tied_three_lap_config())

    def test_extra_available_set_is_rejected(self) -> None:
        config = tied_three_lap_config()
        config = replace(
            config,
            tire_sets=config.tire_sets
            + (TireSet("M2", TireCompound.MEDIUM),),
        )
        with self.assertRaisesRegex(ValueError, "exactly one"):
            FullRaceOptimizer(config)

    def test_used_available_set_is_rejected(self) -> None:
        config = tied_three_lap_config()
        tires = tuple(
            replace(tire, initial_age=2)
            if tire.compound is TireCompound.MEDIUM
            else tire
            for tire in config.tire_sets
        )
        with self.assertRaisesRegex(ValueError, "new tire"):
            FullRaceOptimizer(replace(config, tire_sets=tires))


class StartingTireOptimizationTests(unittest.TestCase):
    def test_every_compound_is_evaluated(self) -> None:
        result = FullRaceOptimizer(tied_three_lap_config()).optimize_starting_tire()
        self.assertEqual(
            {option.initial_state.current_tire.compound for option in result.options},
            set(TireCompound),
        )
        self.assertEqual(len(result.options), 3)

    def test_fastest_starting_tire_is_selected(self) -> None:
        config = tied_three_lap_config()
        offsets = {
            TireCompound.SOFT: 0.0,
            TireCompound.MEDIUM: 10.0,
            TireCompound.HARD: 20.0,
        }
        models = tuple(
            CompoundModel(
                compound,
                offsets[compound],
                0.0,
                0.0,
                (20.0,) if compound is TireCompound.SOFT else (),
            )
            for compound in TireCompound
        )
        result = FullRaceOptimizer(
            replace(config, compound_models=models)
        ).optimize_starting_tire()
        self.assertEqual(result.best_option.starting_action.set_id, "S1")
        self.assertEqual(result.best_option.total_time, 315.0)

    def test_starting_tire_skips_warmup_profile(self) -> None:
        config = tied_three_lap_config()
        models = tuple(
            CompoundModel(
                model.compound,
                model.pace_offset,
                model.alpha,
                model.beta,
                (9.0, 4.0) if model.compound is TireCompound.SOFT else (),
            )
            for model in config.compound_models
        )
        result = FullRaceOptimizer(
            replace(config, compound_models=models)
        ).optimize_starting_tire()
        soft = next(
            option
            for option in result.options
            if option.initial_state.current_tire.compound is TireCompound.SOFT
        )
        self.assertEqual(soft.initial_state.warmup_step, 2)

    def test_equal_times_use_canonical_set_order(self) -> None:
        result = FullRaceOptimizer(tied_three_lap_config()).optimize_starting_tire()
        self.assertEqual(
            tuple(option.starting_action.set_id for option in result.options),
            ("H1", "M1", "S1"),
        )
        self.assertEqual(result.best_option.starting_action.set_id, "H1")

    def test_all_illegal_starting_options_raise_clear_error(self) -> None:
        config = replace(tied_three_lap_config(), race_laps=1)
        with self.assertRaisesRegex(ValueError, "no legal full-race strategy"):
            FullRaceOptimizer(config).optimize_starting_tire()

    def test_repeated_optimization_reuses_solver_cache(self) -> None:
        optimizer = FullRaceOptimizer(tied_three_lap_config())
        first = optimizer.optimize_starting_tire()
        states_after_first = optimizer.solver.evaluated_states
        hits_after_first = optimizer.solver.cache_hits
        second = optimizer.optimize_starting_tire()
        self.assertEqual(first, second)
        self.assertEqual(optimizer.solver.evaluated_states, states_after_first)
        self.assertEqual(optimizer.solver.cache_hits, hits_after_first + 3)

    def test_optimization_does_not_mutate_configuration(self) -> None:
        config = tied_three_lap_config()
        snapshot = config
        FullRaceOptimizer(config).optimize_starting_tire()
        self.assertEqual(config, snapshot)

    def test_higher_degradation_multiplier_moves_soft_stop_earlier(self) -> None:
        config = tied_three_lap_config()
        pace = {
            TireCompound.SOFT: 0.0,
            TireCompound.MEDIUM: 0.5,
            TireCompound.HARD: 0.7,
        }
        alpha = {
            TireCompound.SOFT: 0.12,
            TireCompound.MEDIUM: 0.02,
            TireCompound.HARD: 0.01,
        }
        config = replace(
            config,
            race_laps=10,
            pit_loss=2.0,
            compound_models=tuple(
                CompoundModel(compound, pace[compound], alpha[compound], 0.0)
                for compound in TireCompound
            ),
            rules=RaceRules(
                minimum_distinct_dry_compounds=2,
                maximum_stops=1,
            ),
        )

        gentle = recover_all_plans(
            FullRaceOptimizer(
                config,
                CarPerformanceParameters(degradation_multiplier=0.5),
            )
        )
        harsh = recover_all_plans(
            FullRaceOptimizer(
                config,
                CarPerformanceParameters(degradation_multiplier=2.0),
            )
        )
        gentle_soft = next(
            plan
            for plan in gentle.plans
            if plan.starting_compound is TireCompound.SOFT
        )
        harsh_soft = next(
            plan
            for plan in harsh.plans
            if plan.starting_compound is TireCompound.SOFT
        )
        self.assertLess(harsh_soft.pit_laps[0], gentle_soft.pit_laps[0])


if __name__ == "__main__":
    unittest.main()
