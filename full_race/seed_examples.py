"""Reproducibility example: python -B -m full_race.seed_examples."""

from dataclasses import replace

from full_race.game_team_examples import game_team_config, run_game_teams
from full_race.passing_report import verify_passing_replay
from full_race.models import SelectStartingTire


def seeded_example_config(seed):
    config = game_team_config()
    return replace(config, race_seed=seed, race_control_seed=0,
                   passing=replace(config.passing, seed=0),
                   background_traffic=replace(config.background_traffic, seed=0))


def main():
    previous = None
    for seed in (42, 42, 43):
        config, environment, teams, result = run_game_teams(config=seeded_example_config(seed))
        race = result.environment_result
        print(f"Race seed {seed}: {race.seeds}")
        print("Finish:", ", ".join(
            f"{car.car_id} +{car.gap_to_leader:.3f}s"
            for car in race.final_classification.ordered_cars))
        evidence = (race, tuple(tuple(team.payoff_history) for team in teams))
        if previous is not None and seed == 42:
            if evidence != previous:
                raise RuntimeError("same-seed fresh team replay differs")
            print("Same-seed results and payoff tables: identical")
        starting_tires = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id)
                          for team in teams}
        replay = verify_passing_replay(config, environment.entries, starting_tires, environment.history)
        print(f"Recorded-action replay: {replay.verified_laps} laps, complete={replay.complete_race}")
        previous = evidence


if __name__ == "__main__":
    main()
