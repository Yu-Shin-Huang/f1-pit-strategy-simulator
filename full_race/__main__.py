"""Command-line runner for full-race Phase 1 strategy scenarios."""

import argparse

from full_race.controllers import (
    FixedPlanRaceController,
    MultiCarRaceRunner,
    format_controlled_race_result,
)
from full_race.game_team import GameTheoryTeamController
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import (
    format_family_plans,
    format_k_best_plans,
    format_plan_comparison,
    recover_all_plans,
    recover_best_family_plans,
    recover_k_best_plans,
)
from full_race.scenarios import FULL_RACE_SCENARIOS, get_full_race_scenario
from models import TireCompound
from full_race.pit_windows import calculate_family_pit_windows, format_pit_windows
from full_race.plan_execution import (
    format_phase_three_completion,
    format_phase_two_completion,
    validate_phase_three_completion,
    validate_phase_two_completion,
)
from full_race.race_control_validation import (
    format_phase_four_validation,
    validate_phase_four_scenarios,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the deterministic full-race strategy planner."
    )
    parser.add_argument(
        "--scenario",
        default="singapore-2019-full-race",
        choices=tuple(FULL_RACE_SCENARIOS),
    )
    parser.add_argument(
        "--lap-by-lap",
        action="store_true",
        help="include every lap of the winning policy",
    )
    ranking = parser.add_mutually_exclusive_group()
    ranking.add_argument(
        "--top-k",
        type=int,
        help="show the best plan from each of the top K strategy families",
    )
    ranking.add_argument(
        "--top-k-exact",
        type=int,
        help="show the true top K exact paths, including similar families",
    )
    ranking.add_argument(
        "--pit-windows",
        type=int,
        metavar="K",
        help="show pace-based pit windows for the best plan in K families",
    )
    ranking.add_argument(
        "--validate-phase-2",
        action="store_true",
        help="run the executable Phase 2 completion gate",
    )
    ranking.add_argument(
        "--validate-phase-3",
        action="store_true",
        help="run the executable mixed-controller Phase 3 completion gate",
    )
    ranking.add_argument(
        "--validate-phase-4",
        action="store_true",
        help="run the fixed scripted race-control Phase 4 completion gate",
    )
    ranking.add_argument(
        "--validate-phase-5",
        action="store_true",
        help="run the executable Phase 5.12 traffic, passing, and team-decision completion gate",
    )
    ranking.add_argument(
        "--three-car-fixed",
        action="store_true",
        help="run three conditional Bellman plans as fixed controllers",
    )
    ranking.add_argument(
        "--three-car-game",
        action="store_true",
        help="run three independent game-theory pit-and-pace teams",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.validate_phase_5:
        from full_race.phase_five_validation import format_phase_five_completion, validate_phase_five_completion
        print(format_phase_five_completion(validate_phase_five_completion()))
        return
    if args.validate_phase_4:
        print(format_phase_four_validation(validate_phase_four_scenarios()))
        return

    scenario = get_full_race_scenario(args.scenario)
    print(scenario.description)
    print(f"Historical reference: {scenario.historical_strategy}")
    print()

    if args.three_car_fixed or args.three_car_game:
        comparison = recover_all_plans(FullRaceOptimizer(scenario.config))
        plans_by_compound = {
            plan.starting_compound: plan for plan in comparison.plans
        }
        entries = tuple(
            CarEntry(
                car_id=f"car_{index}",
                display_name=f"Car {index}",
                initial_time_offset=(index - 1) * 0.2,
            )
            for index in range(1, 4)
        )
        ordered_plans = tuple(
            plans_by_compound[compound]
            for compound in (
                TireCompound.SOFT,
                TireCompound.MEDIUM,
                TireCompound.HARD,
            )
        )
        environment = MultiCarRaceEnvironment(scenario.config, entries)
        runner = MultiCarRaceRunner(
            environment,
            tuple(
                (
                    GameTheoryTeamController(
                        entry.car_id, scenario.config, plan
                    )
                    if args.three_car_game
                    else FixedPlanRaceController(entry.car_id, plan)
                )
                for entry, plan in zip(entries, ordered_plans)
            ),
        )
        print(format_controlled_race_result(runner.run_to_finish()))
    elif args.validate_phase_3:
        print(
            format_phase_three_completion(
                validate_phase_three_completion(scenario.config)
            )
        )
    elif args.validate_phase_2:
        print(format_phase_two_completion(validate_phase_two_completion(scenario.config)))
    elif args.pit_windows is not None:
        families = recover_best_family_plans(scenario.config, args.pit_windows)
        print(format_pit_windows(calculate_family_pit_windows(scenario.config, families)))
    elif args.top_k is not None:
        families = recover_best_family_plans(scenario.config, args.top_k)
        print(format_family_plans(families))
    elif args.top_k_exact is not None:
        alternatives = recover_k_best_plans(scenario.config, args.top_k_exact)
        print(format_k_best_plans(alternatives))
    else:
        optimizer = FullRaceOptimizer(scenario.config)
        comparison = recover_all_plans(optimizer)
        print(
            format_plan_comparison(
                comparison,
                include_lap_by_lap=args.lap_by_lap,
            )
        )
        print()
        print(
            f"Bellman states: {optimizer.solver.evaluated_states}; "
            f"cache hits: {optimizer.solver.cache_hits}"
        )
    print()
    print("Model notes:")
    for note in scenario.calibration_notes:
        print(f"- {note}")


if __name__ == "__main__":
    main()
