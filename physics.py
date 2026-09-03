"""Pure timing and compound-specific tire-degradation calculations."""

from models import RaceParameters, TireCompound


def lap_time(tire_age: int, parameters: RaceParameters, compound: TireCompound) -> float:
    tire = parameters.tire(compound)
    return tire.base_time + tire.alpha * tire_age + tire.beta * tire_age**2


def stint_time(
    tire_age: int, laps: int, parameters: RaceParameters, compound: TireCompound
) -> float:
    return sum(
        lap_time(tire_age + offset, parameters, compound) for offset in range(laps)
    )


def remaining_time(
    tire_age: int,
    current_compound: TireCompound,
    laps_remaining: int,
    pit_offset: int,
    new_compound: TireCompound,
    parameters: RaceParameters,
    *,
    extra_pit_penalty: float = 0.0,
    clean_air_laps: int = 0,
) -> float:
    if not 0 <= pit_offset < laps_remaining:
        raise ValueError("pit_offset must identify one of the remaining laps")

    before_stop = stint_time(tire_age, pit_offset, parameters, current_compound)
    new_tire = parameters.tire(new_compound)
    pit_lap = new_tire.base_time + parameters.pit_loss + new_tire.warmup_penalty
    after_stop = stint_time(
        0, laps_remaining - pit_offset - 1, parameters, new_compound
    )
    return (
        before_stop
        + pit_lap
        + after_stop
        + extra_pit_penalty
        - parameters.clean_air_bonus * clean_air_laps
    )


def finish_payoff(gap: float, time_a: float, time_b: float) -> float:
    return time_a - (gap + time_b)

