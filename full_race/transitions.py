"""Immutable state transitions for full-race strategy actions."""

from dataclasses import dataclass, replace

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    Pit,
    RaceAction,
    RaceControlState,
    RaceControlStatus,
    StayOut,
    StrategyState,
    WEAR_UNITS_PER_NORMAL_LAP,
    legal_race_actions,
)
from full_race.physics import LapTimeBreakdown, calculate_lap_time
from full_race.interactions import FollowingEffect, calculate_following_effect


@dataclass(frozen=True)
class TransitionResult:
    """Immediate timing and next state produced by one legal action."""

    action: RaceAction
    lap_time: LapTimeBreakdown
    pit_loss: float
    wear_increment_units: int
    next_state: StrategyState
    following_effect: FollowingEffect = FollowingEffect()

    @property
    def immediate_time(self) -> float:
        return self.lap_time.total_time + self.pit_loss


def advance_warmup_step(profile_length: int, current_step: int) -> int:
    """Advance warm-up while canonicalizing every fully warm state."""
    if profile_length < 0 or current_step < 0:
        raise ValueError("warm-up profile length and step must be non-negative")
    return min(current_step + 1, profile_length)


def _stay_out_transition(
    config: FullRaceConfig,
    state: StrategyState,
    action: StayOut,
    lap_time: LapTimeBreakdown,
    wear_increment: int,
) -> TransitionResult:
    model = config.compound_model(state.current_tire.compound)
    next_state = replace(
        state,
        lap=state.lap + 1,
        current_tire_age=state.current_tire_age + 1,
        warmup_step=advance_warmup_step(
            len(model.warmup_profile), state.warmup_step
        ),
        effective_wear_units=state.effective_wear_units + wear_increment,
    )
    return TransitionResult(
        action,
        lap_time,
        0.0,
        wear_increment,
        next_state,
    )


def _pit_transition(
    config: FullRaceConfig,
    state: StrategyState,
    action: Pit,
    lap_time: LapTimeBreakdown,
    pit_loss: float,
    wear_increment: int,
) -> TransitionResult:
    selected_tire = state.remaining_tires.get(action.set_id)
    next_state = StrategyState(
        lap=state.lap + 1,
        current_tire=selected_tire,
        current_tire_age=selected_tire.initial_age,
        remaining_tires=state.remaining_tires.without(selected_tire.set_id),
        compounds_used=state.compounds_used | {selected_tire.compound},
        stops_completed=state.stops_completed + 1,
        warmup_step=0,
        effective_wear_units=(
            selected_tire.initial_age * WEAR_UNITS_PER_NORMAL_LAP
        ),
    )
    return TransitionResult(
        action,
        lap_time,
        pit_loss,
        wear_increment,
        next_state,
    )


def transition(
    config: FullRaceConfig,
    state: StrategyState,
    action: RaceAction,
    car_performance: CarPerformanceParameters | None = None,
    race_control_status: RaceControlStatus | None = None,
    *,
    car_ahead_id: str | None = None,
    starting_gap: float | None = None,
) -> TransitionResult:
    """Apply a legal action after calculating the current lap on the old tire."""
    if action not in legal_race_actions(config, state):
        raise ValueError("action is not legal from the current state")

    status = race_control_status or RaceControlStatus()
    if not isinstance(status, RaceControlStatus):
        raise TypeError("race_control_status must be RaceControlStatus")
    lap_time = calculate_lap_time(
        config,
        state,
        car_performance,
        action.mode,
    )
    wear_increment = config.pace_mode_model(action.mode).wear_increment_units
    pit_loss = config.pit_loss
    if status.state in (RaceControlState.VSC, RaceControlState.SAFETY_CAR):
        parameters = (
            config.vsc_parameters
            if status.state is RaceControlState.VSC
            else config.safety_car_parameters
        )
        target_time = max(
            lap_time.total_time,
            (
                config.track_base_time
                + lap_time.fuel_penalty
                + parameters.lap_time_delta
            ),
        )
        lap_time = replace(
            lap_time,
            race_control_adjustment=target_time - lap_time.total_time,
        )
        wear_increment = max(
            1,
            round(
                WEAR_UNITS_PER_NORMAL_LAP
                * parameters.tire_wear_multiplier
            ),
        )
        pit_loss *= parameters.pit_loss_multiplier
    effect = calculate_following_effect(
        config.track_interactions, status.state, wear_increment,
        car_ahead_id, starting_gap,
    )
    lap_time = replace(
        lap_time, dirty_air_loss=effect.time_loss,
        close_range_time_gain=effect.close_range_time_gain,
    )
    wear_increment += effect.added_wear_units
    if isinstance(action, StayOut):
        outcome = _stay_out_transition(
            config, state, action, lap_time, wear_increment
        )
    elif isinstance(action, Pit):
        outcome = _pit_transition(
            config, state, action, lap_time, pit_loss, wear_increment
        )
    else:
        raise TypeError(f"unsupported race action: {type(action).__name__}")
    return replace(outcome, following_effect=effect)
