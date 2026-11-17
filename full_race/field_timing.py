"""Shared lap-boundary ordering and Safety Car compression arithmetic."""

from functools import cmp_to_key

from full_race.models import FullRaceConfig


def time_order(times: dict[str, float], previous_order: tuple[str, ...]) -> tuple[str, ...]:
    ranks = {car: index for index, car in enumerate(previous_order)}
    def compare(left, right):
        difference = times[left] - times[right]
        if abs(difference) > 1e-9:
            return -1 if difference < 0 else 1
        return (ranks[left] > ranks[right]) - (ranks[left] < ranks[right])
    return tuple(sorted(times, key=cmp_to_key(compare)))


def compressed_safety_car_times(config: FullRaceConfig, times: dict[str, float], order: tuple[str, ...], ending: bool):
    leader = times[order[0]]
    parameters = config.safety_car_parameters
    result = {}
    for index, car in enumerate(order):
        target = index * parameters.queue_gap
        excess = max(0.0, times[car] - leader - target)
        gap = target if ending else target + excess * parameters.compression_remaining_fraction
        result[car] = leader + gap
    return result
