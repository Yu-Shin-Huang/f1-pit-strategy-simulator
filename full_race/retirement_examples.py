"""Run independent teams with retirement risk: python -B -m full_race.retirement_examples."""
from full_race.controllers import format_controlled_race_result
from full_race.game_team_examples import run_game_teams
from full_race.seed_examples import seeded_example_config
from full_race.multi_car_environment import CarEntry
from full_race.retirement import TEAM_RETIREMENT_RISKS


def run(seed):
    entries = tuple(CarEntry(str(index), name, initial_time_offset=offset,
                            retirement_risk=TEAM_RETIREMENT_RISKS[name])
                    for index, name, offset in ((1, 'Red Bull', 0), (2, 'Mercedes', .25), (3, 'Ferrari', .4)))
    return run_game_teams(config=seeded_example_config(seed), entries=entries)


def main():
    for seed in range(6):
        config, environment, teams, result = run(seed)
        print(f'\nRace seed {seed} (synthetic eight laps, all-cause risk scaled to race length)')
        print(format_controlled_race_result(result))
        for team in teams:
            car = result.environment_result.for_car(team.car_id)
            print(f'Car {team.car_id}: {len(team.payoff_history)} pace/pit stages; '
                  f'DNF lap={car.retirement_lap}')


if __name__ == '__main__':
    main()
