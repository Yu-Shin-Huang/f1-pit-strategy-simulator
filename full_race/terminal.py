"""Terminal legality and state-consistency checks for full-race planning."""

import math

from full_race.models import (
    FullRaceConfig,
    StrategyState,
    WEAR_UNITS_PER_NORMAL_LAP,
)


def validate_state_consistency(
    config: FullRaceConfig, state: StrategyState
) -> None:
    """Reject states that cannot result from this race configuration."""
    if state.lap > config.race_laps + 1:
        raise ValueError("state is beyond the terminal lap")

    configured = {tire.set_id: tire for tire in config.available_inventory.sets}
    current = configured.get(state.current_tire.set_id)
    if current is None or current != state.current_tire:
        raise ValueError("current tire is not an available configured set")

    for tire in state.remaining_tires.sets:
        configured_tire = configured.get(tire.set_id)
        if configured_tire is None or configured_tire != tire:
            raise ValueError("remaining inventory contains an unknown tire set")

    remaining_ids = {tire.set_id for tire in state.remaining_tires.sets}
    consumed = tuple(
        tire for tire in configured.values() if tire.set_id not in remaining_ids
    )
    if state.current_tire.set_id not in {tire.set_id for tire in consumed}:
        raise ValueError("current tire has not been consumed from inventory")
    if len(consumed) != state.stops_completed + 1:
        raise ValueError("stop count is inconsistent with consumed tire sets")
    if state.stops_completed > config.rules.maximum_stops:
        raise ValueError("stop count exceeds the configured maximum")

    consumed_compounds = frozenset(tire.compound for tire in consumed)
    if state.compounds_used != consumed_compounds:
        raise ValueError("compounds used are inconsistent with consumed tire sets")

    if state.current_tire_age < state.current_tire.initial_age:
        raise ValueError("current tire age precedes its initial age")
    completed_race_laps = state.lap - 1
    if state.current_tire_age > state.current_tire.initial_age + completed_race_laps:
        raise ValueError("current tire age exceeds the possible completed laps")

    completed_stint_laps = state.current_tire_age - state.current_tire.initial_age
    initial_wear = state.current_tire.initial_age * WEAR_UNITS_PER_NORMAL_LAP
    increments = tuple(
        model.wear_increment_units for model in config.pace_mode_models
    ) + (
        max(
            1,
            round(
                WEAR_UNITS_PER_NORMAL_LAP
                * config.vsc_parameters.tire_wear_multiplier
            ),
        ),
        max(
            1,
            round(
                WEAR_UNITS_PER_NORMAL_LAP
                * config.safety_car_parameters.tire_wear_multiplier
            ),
        ),
    )
    minimum_wear = initial_wear + completed_stint_laps * min(increments)
    maximum_increment = max(increments)
    if config.track_interactions.enabled:
        maximum_increment = max(
            maximum_increment,
            max(
                round(model.wear_increment_units * (
                    1.0 + config.track_interactions.maximum_dirty_air_wear_increase
                ))
                for model in config.pace_mode_models
            ),
        )
    maximum_wear = initial_wear + completed_stint_laps * maximum_increment
    if not minimum_wear <= state.effective_wear_units <= maximum_wear:
        raise ValueError("effective wear is inconsistent with the completed stint")

    profile_length = len(
        config.compound_model(state.current_tire.compound).warmup_profile
    )
    if state.warmup_step > profile_length:
        raise ValueError("warm-up step exceeds the compound profile")


def is_terminal(config: FullRaceConfig, state: StrategyState) -> bool:
    """Return whether all configured race laps have been completed."""
    if state.lap > config.race_laps + 1:
        raise ValueError("state is beyond the terminal lap")
    return state.lap == config.race_laps + 1


def terminal_future_cost(config: FullRaceConfig, state: StrategyState) -> float:
    """Return zero for a legal finish and infinity for a rule-breaking finish."""
    validate_state_consistency(config, state)
    if not is_terminal(config, state):
        raise ValueError("terminal future cost requires a terminal state")
    if (
        len(state.compounds_used)
        < config.rules.minimum_distinct_dry_compounds
    ):
        return math.inf
    return 0.0
