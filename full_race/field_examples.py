"""Synthetic three-car battles. Run: python -m full_race.field_examples"""

from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters, CompoundModel, FullRaceConfig, PassingMode,
    PassingParameters, RaceRules, SelectStartingTire, StayOut, TireSet, TrackInteractionParameters,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from models import TireCompound


def run_field_example(offsets=(0, .25, 4), pace=(0, 0, 0), success=False, battle_costs=True):
    track = TrackInteractionParameters.balanced()
    if not battle_costs:
        track = replace(track, failed_attack_time_loss=0, defending_time_loss=0)
    config = FullRaceConfig(
        race_name='Synthetic three-car example', race_laps=1, track_base_time=100,
        pit_loss=5, lap_1_fuel_time_loss=0,
        compound_models=tuple(CompoundModel(compound, 0, 0, 0) for compound in TireCompound),
        tire_sets=tuple(TireSet(compound.value, compound) for compound in TireCompound),
        rules=RaceRules(minimum_distinct_dry_compounds=1, maximum_stops=1),
        track_interactions=track,
        passing=PassingParameters(PassingMode.DETERMINISTIC, score_threshold=0 if success else 20),
    )
    entries = tuple(CarEntry(name, name.title() + ' Car', CarPerformanceParameters(speed), offset)
                    for name, speed, offset in zip(('first', 'second', 'third'), pace, offsets))
    env = MultiCarRaceEnvironment(config, entries)
    env.reset({car.car_id: SelectStartingTire(TireCompound.HARD.value) for car in entries})
    result = env.step({car.car_id: StayOut() for car in entries})
    assert all(car.legal_finish for _, car in env.result().cars)
    return result


def main():
    print('Synthetic deterministic three-car environment runs; balanced profile, passing point 60%.')
    actual = run_field_example()
    comparison = run_field_example(battle_costs=False)
    print('\nFailed front battle: attacker loses 0.100 s and defender loses 0.100 s.')
    print('Car    | Extra lap time versus zero battle costs | Gap to leader before | After')
    for car in actual.ending_classification.ordered_cars:
        cost = actual.for_car(car.car_id).record.total_time - comparison.for_car(car.car_id).record.total_time
        before = actual.starting_classification.for_car(car.car_id).gap_to_leader
        print(f'{car.car_id:6} | {cost:39.3f} | {before:20.3f} | {car.gap_to_leader:.3f}')
    gain = (comparison.ending_classification.for_car('third').gap_to_leader
            - actual.ending_classification.for_car('third').gap_to_leader)
    print(f'Third Car gains {gain:.3f} s from the battle without a special bonus.')
    for title, offsets, pace in (
        ('Front pass with a close Third Car', (0, .25, .4), (0, -1, -2)),
        ('Rear pass catches the First Car but cannot pass twice', (0, .8, 1.05), (0, 0, -4)),
    ):
        lap = run_field_example(offsets, pace, success=True)
        print('\n' + title)
        for selected in lap.passing_outcomes:
            print(f'  {selected.attacker_id} vs {selected.defender_id}: {selected.branch.value}; '
                  f'applied={selected.applied_to_classification}; reason={selected.deferred_reason or selected.assessment.exclusion}')
        print('  Finish: ' + ' -> '.join(car.car_id for car in lap.ending_classification.ordered_cars))
        print('  Gaps ahead: ' + ', '.join(f'{car.car_id} {car.gap_to_car_ahead:.3f} s'
                                          for car in lap.ending_classification.ordered_cars[1:]))


if __name__ == '__main__':
    main()
