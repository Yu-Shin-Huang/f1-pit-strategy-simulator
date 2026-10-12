"""Pure green-flag lap physics for the deterministic full-race planner."""

from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    CompoundModel,
    FullRaceConfig,
    StrategyState,
)


@dataclass(frozen=True)
class LapTimeBreakdown:
    """Inspectable components of one clean-air, green-flag lap."""

    track_base_time: float
    fuel_penalty: float
    compound_pace_offset: float
    car_pace_offset: float
    degradation_loss: float
    warmup_loss: float

    @property
    def total_time(self) -> float:
        return (
            self.track_base_time
            + self.fuel_penalty
            + self.compound_pace_offset
            + self.car_pace_offset
            + self.degradation_loss
            + self.warmup_loss
        )


def shared_fuel_penalty(config: FullRaceConfig, lap: int) -> float:
    """Return the environment-wide fuel time loss for a scheduled race lap.

    Every car receives the full configured loss on lap one. One equal fraction
    is removed after every completed lap, leaving one fraction on the final
    lap.
    """
    if not 1 <= lap <= config.race_laps:
        raise ValueError("lap must be within the scheduled race distance")
    laps_of_fuel_remaining = config.race_laps - lap + 1
    return config.lap_1_fuel_time_loss * (
        laps_of_fuel_remaining / config.race_laps
    )


def tire_degradation(model: CompoundModel, tire_age: int) -> float:
    """Return linear plus quadratic degradation for a tire age."""
    if tire_age < 0:
        raise ValueError("tire_age must be non-negative")
    return model.alpha * tire_age + model.beta * tire_age**2


def warmup_penalty(model: CompoundModel, warmup_step: int) -> float:
    """Return the penalty at a compound's current discrete warm-up step."""
    if warmup_step < 0:
        raise ValueError("warmup_step must be non-negative")
    if warmup_step >= len(model.warmup_profile):
        return 0.0
    return model.warmup_profile[warmup_step]


def calculate_lap_time(
    config: FullRaceConfig,
    state: StrategyState,
    car_performance: CarPerformanceParameters | None = None,
) -> LapTimeBreakdown:
    """Calculate one normal lap without pit loss or state mutation."""
    performance = car_performance or CarPerformanceParameters()
    model = config.compound_model(state.current_tire.compound)
    return LapTimeBreakdown(
        track_base_time=config.track_base_time,
        fuel_penalty=shared_fuel_penalty(config, state.lap),
        compound_pace_offset=model.pace_offset,
        car_pace_offset=performance.clean_air_pace_offset,
        degradation_loss=(
            tire_degradation(model, state.current_tire_age)
            * performance.degradation_multiplier
        ),
        warmup_loss=(
            warmup_penalty(model, state.warmup_step)
            * performance.warmup_multiplier
        ),
    )
