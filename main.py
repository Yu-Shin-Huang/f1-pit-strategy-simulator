"""Command-line entry point for the F1 pit strategy simulator."""

import argparse

from models import RaceParameters, RaceState
from scenarios import SCENARIOS, get_scenario
from solver import StrategySolver


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument(
        "--scenario", choices=sorted(SCENARIOS), help="load a real-race preset"
    )
    command.add_argument("--list-scenarios", action="store_true")
    command.add_argument("--lap", type=int, help="first simulated race lap")
    command.add_argument("--laps", type=int, help="laps remaining")
    command.add_argument("--gap", type=float, help="B's gap behind A, seconds")
    command.add_argument("--age-a", type=int, help="Car A tire age")
    command.add_argument("--age-b", type=int, help="Car B tire age")
    command.add_argument("--base-time", type=float)
    command.add_argument("--alpha", type=float)
    command.add_argument("--beta", type=float)
    command.add_argument("--pit-loss", type=float)
    command.add_argument("--traffic-penalty", type=float)
    command.add_argument("--clean-air-bonus", type=float)
    command.add_argument("--warmup-penalty", type=float)
    return command


def main() -> None:
    args = parser().parse_args()
    if args.list_scenarios:
        for scenario in SCENARIOS.values():
            print(f"{scenario.name}: {scenario.description}")
        return

    scenario = get_scenario(args.scenario) if args.scenario else None
    default_parameters = scenario.parameters if scenario else RaceParameters()
    default_state = scenario.state if scenario else RaceState(40, 18, 2.0, 18, 16)

    def selected(value: float | int | None, fallback: float | int) -> float | int:
        return fallback if value is None else value

    parameters = RaceParameters(
        base_time=selected(args.base_time, default_parameters.base_time),
        alpha=selected(args.alpha, default_parameters.alpha),
        beta=selected(args.beta, default_parameters.beta),
        pit_loss=selected(args.pit_loss, default_parameters.pit_loss),
        traffic_penalty=selected(
            args.traffic_penalty, default_parameters.traffic_penalty
        ),
        clean_air_bonus=selected(
            args.clean_air_bonus, default_parameters.clean_air_bonus
        ),
        warmup_penalty=selected(
            args.warmup_penalty, default_parameters.warmup_penalty
        ),
    )
    state = RaceState(
        selected(args.lap, default_state.current_lap),
        selected(args.laps, default_state.laps_remaining),
        selected(args.gap, default_state.gap),
        selected(args.age_a, default_state.tire_age_a),
        selected(args.age_b, default_state.tire_age_b),
    )
    if scenario:
        print(f"Scenario: {scenario.description}")
        print(f"Actual race: {scenario.actual_outcome}")
    StrategySolver(parameters).run(state)


if __name__ == "__main__":
    main()
