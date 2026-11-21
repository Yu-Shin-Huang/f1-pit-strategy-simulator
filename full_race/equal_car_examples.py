"""Equal-car baseline before controller comparison: python -B -m full_race.equal_car_examples."""
from full_race.controllers import MultiCarRaceRunner, format_controlled_race_result
from full_race.game_team import GameTheoryTeamController
from full_race.models import CarPerformanceParameters, SelectStartingTire
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.passing_report import verify_passing_replay
from full_race.seed_examples import seeded_example_config


def run_equal_cars(seed=42):
    config = seeded_example_config(seed)
    # Same physics, inventory, zero retirement risk and no physics uncertainty.
    # Each independent controller receives the same best nominal pre-race plan,
    # instead of being assigned Soft/Medium/Hard by starting position.
    performance = CarPerformanceParameters()
    plan = min(recover_all_plans(FullRaceOptimizer(config, performance)).plans,
               key=lambda candidate: candidate.predicted_total_time)
    entries = tuple(CarEntry(str(index), f'Car {index}', performance, offset)
                    for index, offset in ((1, 0), (2, .25), (3, .4)))
    teams = tuple(GameTheoryTeamController(entry.car_id, config, plan) for entry in entries)
    environment = MultiCarRaceEnvironment(config, entries)
    result = MultiCarRaceRunner(environment, teams).run_to_finish()
    if not all(car.legal_finish for _, car in result.environment_result.cars):
        raise RuntimeError('equal-car example has an illegal finish')
    starts = {team.car_id: SelectStartingTire(plan.starting_tire_set_id) for team in teams}
    verify_passing_replay(config, entries, starts, environment.history)
    return config, environment, teams, result


def main():
    for seed in (42, 43):
        config, environment, teams, result = run_equal_cars(seed)
        print(f'\nSeed {seed}: {config.race_laps} laps; identical nominal cars')
        print('Pace offset 0s/lap, degradation x1, warm-up x1; uncertainty and retirement disabled.')
        print(f'All three independently start {teams[0].plan.starting_compound.value}, selected by the same nominal optimizer.')
        for lap in environment.history:
            print(f'Lap {lap.completed_lap}: ' + ', '.join(
                f'{car.car_id} {car.record.action!r}' for car in lap.car_results))
        print(format_controlled_race_result(result))
        print('Legal finishes and exact action replay: PASS')


if __name__ == '__main__':
    main()
