"""Deterministic whole-lap following effects from a starting snapshot."""

import math
from dataclasses import dataclass

from full_race.models import RaceControlState, TrackInteractionParameters


@dataclass(frozen=True)
class FollowingEffect:
    """Authoritative diagnostic; added wear belongs to the outgoing tire."""

    car_ahead_id: str | None = None
    starting_gap: float | None = None
    strength: float = 0.0
    time_loss: float = 0.0
    added_wear_units: int = 0
    close_range_strength: float = 0.0
    close_range_time_gain: float = 0.0


def calculate_following_effect(
    parameters: TrackInteractionParameters,
    race_control_state: RaceControlState,
    base_wear_increment: int,
    car_ahead_id: str | None = None,
    starting_gap: float | None = None,
) -> FollowingEffect:
    """Scale linearly with gap; round total wear once using Python round.

    Disabled profiles return the neutral record to preserve earlier results.
    Enabled profiles retain starting context even when the effect is zero.
    """
    if (car_ahead_id is None) != (starting_gap is None):
        raise ValueError("car ahead and starting gap must be supplied together")
    if starting_gap is not None and (
        not math.isfinite(starting_gap) or starting_gap < 0
    ):
        raise ValueError("starting gap must be finite and non-negative")
    if not parameters.enabled:
        return FollowingEffect()
    strength = 0.0
    close_range_strength = 0.0
    if starting_gap is not None and race_control_state is RaceControlState.GREEN:
        strength = max(0.0, 1.0 - starting_gap / parameters.following_threshold_seconds)
        close_range_strength = max(
            0.0, 1.0 - starting_gap / parameters.attack_threshold_seconds
        )
    added_wear = round(
        base_wear_increment * (1.0 + strength * parameters.maximum_dirty_air_wear_increase)
    ) - base_wear_increment
    return FollowingEffect(
        car_ahead_id, starting_gap, strength,
        strength * parameters.maximum_dirty_air_time_loss, added_wear,
        close_range_strength, close_range_strength * parameters.attack_time_gain,
    )
