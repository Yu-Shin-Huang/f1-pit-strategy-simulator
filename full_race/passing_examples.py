"""Run small seeded races illustrating early/late pass gaps and counterpasses.

Run from the repository root: python -m full_race.passing_examples
All parameters are synthetic. These are environment runs, not hand-built gaps.
"""

from dataclasses import replace

from full_race.models import (
    CarPerformanceParameters, CompoundModel, DriverPaceMode, FullRaceConfig,
    PassingMode, PassingParameters, RaceRules, SelectStartingTire, StayOut,
    TireSet, TrackInteractionParameters, standard_pace_mode_models,
)
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from models import TireCompound


def create_example_environment(fraction: float, advantage: float, seed: int = 4):
    config = FullRaceConfig(
        race_name="Synthetic pass-gap example", race_laps=2,
        track_base_time=100.0, pit_loss=5.0, lap_1_fuel_time_loss=0.0,
        compound_models=tuple(CompoundModel(compound, 0, 0, 0) for compound in TireCompound),
        tire_sets=tuple(TireSet(compound.value, compound) for compound in TireCompound),
        rules=RaceRules(minimum_distinct_dry_compounds=1, maximum_stops=1),
        pace_mode_models=standard_pace_mode_models(),
        track_interactions=replace(TrackInteractionParameters.balanced(), primary_overtake_point_fraction=fraction),
        passing=PassingParameters(PassingMode.STOCHASTIC, seed=seed),
    )
    entries = (
        CarEntry('first', 'First Car'),
        CarEntry('second', 'Second Car', CarPerformanceParameters(-advantage), .25),
        CarEntry('third', 'Third Car', initial_time_offset=30),
    )
    env = MultiCarRaceEnvironment(config, entries)
    env.reset({car.car_id: SelectStartingTire(TireCompound.HARD.value) for car in entries})
    return env


def run_example(fraction: float, advantage: float, counterattack: bool = False, seed: int = 4):
    env = create_example_environment(fraction, advantage, seed)
    entries = env.entries
    initial = env.step({car.car_id: StayOut() for car in entries})
    actions = {car.car_id: StayOut() for car in entries}
    if counterattack:
        actions['first'] = StayOut(DriverPaceMode.PUSH)
        actions['second'] = StayOut(DriverPaceMode.CONSERVE)
    next_lap = env.step(actions)
    assert all(car.legal_finish for _, car in env.result().cars)
    return initial, next_lap


def main() -> None:
    print("Synthetic two-lap environment simulations; passing seed 4, starting gap 0.25 s, exit gap 0.20 s.")
    print("Advantages are clean-air seconds/lap; both cars use Normal unless stated.")
    print("Point | Advantage | Lap-1 gap | Next counterpass P | Draw  | Next branch | Next gap")
    for advantage in (.2, .8):
        for fraction in (.5, .6, .9):
            first, second = run_example(fraction, advantage)
            success = first.passing_outcomes[0]
            counter = second.passing_outcomes[0]
            assert success.applied_to_classification
            draw = "--" if counter.draw is None else f"{counter.draw:.3f}"
            print(f"{fraction:5.0%} | {advantage:9.2f} | {success.successful_timing.finishing_gap:9.3f} | "
                  f"{counter.assessment.probability:17.1%} | {draw:5} | {counter.branch.value:11} | "
                  f"{second.ending_classification.ordered_cars[1].gap_to_car_ahead:.3f}")
    first, second = run_example(.9, .2, counterattack=True)
    counter = second.passing_outcomes[0]
    print("\nCounterattack example: 90% pass point, 0.20 s/lap original advantage.")
    print(f"Lap 1: Second Car passes; First Car finishes {first.passing_outcomes[0].successful_timing.finishing_gap:.3f} s behind.")
    print(f"Lap 2: First Car selects Push, Second Car Conserve; counterpass probability "
          f"{counter.assessment.probability:.1%}, draw {counter.draw:.3f}, branch {counter.branch.value}.")
    print(f"Applied: {counter.applied_to_classification}; First Car finishes ahead by "
          f"{second.ending_classification.for_car('second').gap_to_car_ahead:.3f} s. No cooldown.")
    print("\nFailed-pass examples: seed 2; eligible Second Car starts 0.25 s behind.")
    print("P(pass) | Draw  | Projected gap | Attack loss | Defend loss | Final blocking | Finishing gap")
    for advantage in (-.0125, .3275, .6875):
        first, _ = run_example(.6, advantage, seed=2)
        selected = first.passing_outcomes[0]
        timing = selected.failed_timing
        assert timing is not None and selected.applied_to_classification
        print(f"{selected.assessment.probability:7.1%} | {selected.draw:.3f} | "
              f"{timing.projected_gap:13.3f} | {timing.failed_attempt_loss:11.3f} | {timing.defending_loss:11.3f} | "
              f"{timing.blocking_delay:14.3f} | {timing.finishing_gap:13.3f}")
    print("No extra battle wear. Phase 5.8 includes segment-point queue delays; field timings log those separately.")


if __name__ == '__main__':
    main()
