"""Lightweight event-distribution check: python -B -m full_race.event_examples."""
from collections import Counter
from dataclasses import replace
from full_race.seed_examples import seeded_example_config
from full_race.models import RaceControlMode, RaceControlState
from full_race.race_control import RaceControlDirector
from full_race.race_control_profiles import GENERIC_PROFILE


def timeline(seed, laps=61):
    config = replace(seeded_example_config(seed), race_control_mode=RaceControlMode.MARKOV,
                     race_control_events=(), markov_race_control=GENERIC_PROFILE.parameters)
    director = RaceControlDirector(config)
    statuses = [director.reset()]
    for _ in range(laps - 1):
        statuses.append(director.advance_after_lap())
    return tuple(statuses)


def main():
    for seed in (42, 42, 43, 44, 45):
        statuses = timeline(seed)
        events = [(lap, status.state.value) for lap, status in enumerate(statuses, 1)
                  if status.state is not RaceControlState.GREEN]
        print(f'Seed {seed}: {events or "all GREEN"}')
    if timeline(42) != timeline(42):
        raise RuntimeError('seed replay mismatch')
    starts, durations = Counter(), {state: Counter() for state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR)}
    exposure = 0
    for seed in range(2000):
        statuses = timeline(seed)
        for previous, current in zip(statuses, statuses[1:]):
            if previous.state is RaceControlState.GREEN:
                exposure += 1
                starts[current.state] += 1
        for status in statuses:
            if status.ending_this_lap:
                durations[status.state][status.laps_elapsed + 1] += 1
    print(f'2000 races, {exposure} eligible GREEN transitions')
    for state in durations:
        print(f'{state.value}: starts/exposure={starts[state]/exposure:.3%}; completed durations={dict(sorted(durations[state].items()))}')
    print('Durations exclude events censored by the race finish; counts are diagnostic, not calibration.')


if __name__ == '__main__':
    main()
