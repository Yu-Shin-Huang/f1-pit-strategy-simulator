"""Command-line entry point for the F1 pit strategy simulator."""

import argparse

from models import RaceParameters, RaceState
from solver import StrategySolver


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--lap", type=int, default=40, help="first simulated race lap")
    command.add_argument("--laps", type=int, default=18, help="laps remaining")
    command.add_argument("--gap", type=float, default=2.0, help="B's gap behind A, seconds")
    command.add_argument("--age-a", type=int, default=18, help="Car A tire age")
    command.add_argument("--age-b", type=int, default=16, help="Car B tire age")
    command.add_argument("--base-time", type=float, default=90.0)
    command.add_argument("--alpha", type=float, default=0.05)
    command.add_argument("--beta", type=float, default=0.002)
    command.add_argument("--pit-loss", type=float, default=22.0)
    command.add_argument("--traffic-penalty", type=float, default=3.0)
    command.add_argument("--clean-air-bonus", type=float, default=0.5)
    command.add_argument("--warmup-penalty", type=float, default=1.5)
    return command


def main() -> None:
    args = parser().parse_args()
    parameters = RaceParameters(
        base_time=args.base_time,
        alpha=args.alpha,
        beta=args.beta,
        pit_loss=args.pit_loss,
        traffic_penalty=args.traffic_penalty,
        clean_air_bonus=args.clean_air_bonus,
        warmup_penalty=args.warmup_penalty,
    )
    state = RaceState(args.lap, args.laps, args.gap, args.age_a, args.age_b)
    StrategySolver(parameters).run(state)


if __name__ == "__main__":
    main()

