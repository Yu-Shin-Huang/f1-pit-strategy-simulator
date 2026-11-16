"""Proportional split-lap timing for one isolated successful pass."""

from dataclasses import replace

from full_race.interactions import FollowingEffect, calculate_following_effect
from full_race.models import FullRaceConfig, RaceControlState, StayOut, StrategyState
from full_race.passing import PassBranch, PassingCarTiming, PassingOutcome, SuccessfulPassTiming
from full_race.transitions import TransitionResult


def resolve_successful_pass(
    config: FullRaceConfig,
    selected: PassingOutcome,
    elapsed: dict[str, float],
    states: dict[str, StrategyState],
    outcomes: dict[str, TransitionResult],
) -> tuple[dict[str, TransitionResult], PassingOutcome]:
    """Preserve pre-pass travel, synchronize at the pass, then time the exit.

    The later pre-pass arrival anchors completion; neither car gets a time
    credit to catch the other. The former leader exits behind by the configured
    gap. Synchronization costs reconcile this branch with absolute race clocks.
    Background delay is prorated over both portions and charged exactly once.
    Post-pass following strength is evaluated at the exit gap for the remainder.
    """
    if not selected.assessment.eligible or selected.branch is not PassBranch.PASS:
        raise ValueError("successful timing requires an eligible Pass branch")
    attacker, defender = selected.attacker_id, selected.defender_id
    pair = (attacker, defender)
    if any(not isinstance(outcomes[car].action, StayOut) for car in pair):
        raise ValueError("successful pass participants must stay out")
    track = config.track_interactions
    fraction = track.primary_overtake_point_fraction
    remainder = 1.0 - fraction
    base_wear = {car: config.pace_mode_model(outcomes[car].action.mode).wear_increment_units for car in pair}
    pre = {car: outcomes[car].following_effect for car in pair}
    post = {
        attacker: FollowingEffect(),
        defender: calculate_following_effect(
            track, RaceControlState.GREEN, base_wear[defender],
            attacker, track.pass_exit_gap_seconds,
        ),
    }
    clean = {car: outcomes[car].lap_time.clean_air_time for car in pair}
    background = {car: outcomes[car].lap_time.background_traffic_loss for car in pair}
    pre_times = {
        car: fraction * (clean[car] + pre[car].time_loss - pre[car].close_range_time_gain + background[car])
        for car in pair
    }
    post_times = {
        car: remainder * (clean[car] + post[car].time_loss - post[car].close_range_time_gain + background[car])
        for car in pair
    }
    pass_clock = max(elapsed[car] + pre_times[car] for car in pair)
    raw_gap = track.pass_exit_gap_seconds + post_times[defender] - post_times[attacker]
    gap = max(track.minimum_successful_pass_gap_seconds, raw_gap)
    clamp_loss = gap - raw_gap
    resolved = dict(outcomes)
    timing = []
    for car in pair:
        synchronization_loss = pass_clock - (elapsed[car] + pre_times[car])
        if car == defender:
            synchronization_loss += track.pass_exit_gap_seconds
        minimum_gap_loss = clamp_loss if car == defender else 0.0
        dirty_loss = fraction * pre[car].time_loss + remainder * post[car].time_loss
        gain = fraction * pre[car].close_range_time_gain + remainder * post[car].close_range_time_gain
        # Combine unrounded exposure fractions, then round total wear once.
        exposure = fraction * pre[car].strength + remainder * post[car].strength
        wear = round(base_wear[car] * (1 + exposure * track.maximum_dirty_air_wear_increase))
        old = outcomes[car]
        resolved[car] = replace(
            old,
            lap_time=replace(
                old.lap_time, dirty_air_loss=dirty_loss, close_range_time_gain=gain,
                passing_timing_adjustment=synchronization_loss + minimum_gap_loss,
            ),
            wear_increment_units=wear,
            next_state=replace(old.next_state, effective_wear_units=states[car].effective_wear_units + wear),
        )
        timing.append(PassingCarTiming(
            car, pre[car], post[car], pre_times[car], post_times[car],
            synchronization_loss, minimum_gap_loss, wear,
        ))
    resolution = SuccessfulPassTiming(fraction, track.pass_exit_gap_seconds, pass_clock, raw_gap, gap, tuple(timing))
    return resolved, replace(selected, applied_to_classification=True, successful_timing=resolution)
