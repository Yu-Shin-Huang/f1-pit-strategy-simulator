"""Pure timing and tire-degradation calculations."""

from models import RaceParameters


def lap_time(tire_age: int, parameters: RaceParameters) -> float:
    """Return a normal racing lap time for the supplied tire age."""
    return (
        parameters.base_time
        + parameters.alpha * tire_age
        + parameters.beta * tire_age**2
    )


def stint_time(tire_age: int, laps: int, parameters: RaceParameters) -> float:
    """Return time for ``laps`` consecutive laps without a stop."""
    return sum(lap_time(tire_age + offset, parameters) for offset in range(laps))


def remaining_time(
    tire_age: int,
    laps_remaining: int,
    pit_offset: int,
    parameters: RaceParameters,
    *,
    extra_pit_penalty: float = 0.0,
    clean_air_laps: int = 0,
) -> float:
    """Return time to the flag when pitting at a zero-based lap offset.

    A pit lap is modeled exactly as specified: base time plus pit loss and
    warm-up penalty. The following lap starts with tire age zero.
    """
    if not 0 <= pit_offset < laps_remaining:
        raise ValueError("pit_offset must identify one of the remaining laps")

    before_stop = stint_time(tire_age, pit_offset, parameters)
    pit_lap = parameters.base_time + parameters.pit_loss + parameters.warmup_penalty
    after_stop_laps = laps_remaining - pit_offset - 1
    after_stop = stint_time(0, after_stop_laps, parameters)
    return (
        before_stop
        + pit_lap
        + after_stop
        + extra_pit_penalty
        - parameters.clean_air_bonus * clean_air_laps
    )


def finish_payoff(gap: float, time_a: float, time_b: float) -> float:
    """Positive when B overcomes the current gap and wins at the flag."""
    return time_a - (gap + time_b)

