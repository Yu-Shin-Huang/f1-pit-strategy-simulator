"""Command-line runner for full-race Phase 1 strategy scenarios."""

import argparse

from full_race.optimizer import FullRaceOptimizer
from full_race.plan import (
    format_k_best_plans,
    format_plan_comparison,
    recover_all_plans,
    recover_k_best_plans,
)
from full_race.scenarios import FULL_RACE_SCENARIOS, get_full_race_scenario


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
    parser.add_argument(
        "--top-k",
        type=int,
        help="show the true top K exact strategies instead of only rank one",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    scenario = get_full_race_scenario(args.scenario)
    print(scenario.description)
    print(f"Historical reference: {scenario.historical_strategy}")
    print()

    if args.top_k is not None:
        alternatives = recover_k_best_plans(scenario.config, args.top_k)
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
