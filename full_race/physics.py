"""Inspectable base lap physics and race-control timing adjustments."""

from dataclasses import dataclass

from full_race.models import (
    CarPerformanceParameters,
    CompoundModel,
    DriverPaceMode,
    FullRaceConfig,
    StrategyState,
    WEAR_UNITS_PER_NORMAL_LAP,
)


@dataclass(frozen=True)
class LapTimeBreakdown:
    """Inspectable components of one clean-air, green-flag lap."""

    track_base_time: float
    fuel_penalty: float
    compound_pace_offset: float
    car_pace_offset: float
    driver_mode_adjustment: float
    degradation_loss: float
    warmup_loss: float
    race_control_adjustment: float = 0.0
    dirty_air_loss: float = 0.0
    close_range_time_gain: float = 0.0
    background_traffic_loss: float = 0.0
    passing_timing_adjustment: float = 0.0

    @property
    def clean_air_time(self) -> float:
        """GREEN baseline including selected pace, tire wear, and warm-up once."""
        return (
            self.track_base_time
            + self.fuel_penalty
            + self.compound_pace_offset
            + self.car_pace_offset
            + self.driver_mode_adjustment
            + self.degradation_loss
            + self.warmup_loss
        )

    @property
    def total_time(self) -> float:
        return (
            self.clean_air_time
            + self.race_control_adjustment
            + self.dirty_air_loss
            - self.close_range_time_gain
            + self.background_traffic_loss
            + self.passing_timing_adjustment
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


def tire_degradation(model: CompoundModel, effective_wear: float) -> float:
    """Return degradation for normal-lap-equivalent effective wear."""
    if effective_wear < 0:
        raise ValueError("effective wear must be non-negative")
    return model.alpha * effective_wear + model.beta * effective_wear**2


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
    pace_mode: DriverPaceMode = DriverPaceMode.NORMAL,
) -> LapTimeBreakdown:
    """Calculate one normal lap without pit loss or state mutation."""
    performance = car_performance or CarPerformanceParameters()
    model = config.compound_model(state.current_tire.compound)
    mode_model = config.pace_mode_model(pace_mode)
    effective_wear = (
        state.effective_wear_units / WEAR_UNITS_PER_NORMAL_LAP
    )
    return LapTimeBreakdown(
        track_base_time=config.track_base_time,
        fuel_penalty=shared_fuel_penalty(config, state.lap),
        compound_pace_offset=model.pace_offset,
        car_pace_offset=performance.clean_air_pace_offset,
        driver_mode_adjustment=mode_model.lap_time_adjustment,
        degradation_loss=(
            tire_degradation(model, effective_wear)
            * performance.degradation_multiplier
        ),
        warmup_loss=(
            warmup_penalty(model, state.warmup_step)
            * performance.warmup_multiplier
        ),
    )
