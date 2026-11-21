"""Run python -B -m full_race.uncertainty_examples for sampled race physics."""
from dataclasses import replace
from full_race.game_team_examples import run_game_teams
from full_race.seed_examples import seeded_example_config
from full_race.uncertainty import PhysicsUncertaintyParameters
from full_race.models import SelectStartingTire
from full_race.passing_report import verify_passing_replay


def uncertain_config(seed):
    return replace(seeded_example_config(seed), physics_uncertainty=PhysicsUncertaintyParameters(enabled=True))


def main():
    previous = None
    for seed in (42, 42, 43):
        config, environment, teams, result = run_game_teams(config=uncertain_config(seed))
        race = result.environment_result
        print(f'\nSeed {seed}: synthetic eight-lap race, uniform race-constant factors')
        for sample in race.physics_samples:
            car = race.for_car(sample.car_id)
            print(f'Car {sample.car_id}: degradation x{sample.degradation_multiplier:.5f}, '
                  f'warm-up x{sample.warmup_multiplier:.5f}, pace {sample.pace_offset:+.5f}s/lap; '
                  f'actual total {car.total_time:.3f}s')
        print('Order:', ' -> '.join(car.car_id for car in race.final_classification.ordered_cars))
        starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
        replay = verify_passing_replay(config, environment.entries, starts, environment.history)
        print(f'Exact action replay: {replay.verified_laps} laps, complete={replay.complete_race}')
        evidence = (result, tuple(team.payoff_history for team in teams))
        if seed == 42 and previous is not None:
            if evidence != previous:
                raise RuntimeError('same-seed results/payoffs differ')
            print('Fresh teams: identical results and payoff tables')
        previous = evidence
    print('Sampled truth is execution metadata; teams use nominal physics, without automatic learning.')


if __name__ == '__main__':
    main()
