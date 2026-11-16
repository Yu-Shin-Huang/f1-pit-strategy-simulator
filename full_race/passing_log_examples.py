"""Probability logs and replay verification: python -m full_race.passing_log_examples"""

from dataclasses import replace

from full_race.models import SelectStartingTire, StayOut
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.passing_examples import create_example_environment
from full_race.passing_report import format_passing_lap, verify_passing_replay
from models import TireCompound


def main():
    for title, advantage, seed, close_third in (
        ('Successful pass and suppressed overlapping attempt', .2, 4, True),
        ('Failed pass with defending and obstruction losses', .6875, 2, False),
    ):
        env = create_example_environment(.6, advantage, seed)
        if close_third:
            entries = tuple(replace(car, initial_time_offset=.4) if car.car_id == 'third' else car for car in env.entries)
            env = MultiCarRaceEnvironment(env.config, entries)
        starts = {car.car_id: SelectStartingTire(TireCompound.HARD.value) for car in env.entries}
        env.reset(starts)
        while not env.finished:
            env.step({car.car_id: StayOut() for car in env.entries})
        print('\n' + title + ' (synthetic parameters)')
        print(format_passing_lap(env.config, env.history[0]))
        verified = verify_passing_replay(env.config, env.entries, starts, env.history)
        print(f'  Replay VERIFIED: {verified.verified_laps} laps; complete={verified.complete_race}; '
              f'{verified.eligible_attempts} eligible attempts; {verified.applied_battles} applied battles.')


if __name__ == '__main__':
    main()
