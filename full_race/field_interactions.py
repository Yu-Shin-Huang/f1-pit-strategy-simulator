"""Front-to-back, one-battle-per-car resolution for the three-car field.

All cars use one shared proportional segment boundary. This is an aggregate
lap approximation, not a corner-level simulator. Pit cars retain their pit
transitions and can change classification independently of on-track passes.
"""

from dataclasses import replace

from full_race.interactions import calculate_following_effect
from full_race.models import FullRaceConfig, RaceControlState, StayOut, StrategyState
from full_race.passing import (
    FailedPassTiming, FieldCarTiming, PassBranch, PassExclusion, PassingAssessment,
    PassingCarTiming, PassingDirector, PassingOutcome, SuccessfulPassTiming, assess_pass,
)
from full_race.transitions import TransitionResult


def resolve_field_interactions(
    config: FullRaceConfig,
    director: PassingDirector,
    starting_order: tuple[str, ...],
    elapsed: dict[str, float],
    states: dict[str, StrategyState],
    outcomes: dict[str, TransitionResult],
) -> tuple[dict[str, TransitionResult], tuple[PassingOutcome, ...], tuple[FieldCarTiming, ...]]:
    track = config.track_interactions
    fraction = track.primary_overtake_point_fraction
    remainder = 1 - fraction
    order = list(starting_order)
    selected_outcomes = []
    used = set()
    battle = None
    # Each adjacent pair is assessed only when reached. A resolved front battle
    # changes adjacency before the next pair, and suppresses its overlapping draw.
    for index in range(len(order) - 1):
        defender, attacker = order[index:index + 2]
        gap = max(0.0, elapsed[attacker] - elapsed[defender])
        if attacker in used or defender in used:
            assessment = PassingAssessment(gap, PassExclusion.ALREADY_BATTLED)
        else:
            assessment = assess_pass(
                config.passing, track, RaceControlState.GREEN, gap,
                outcomes[defender].lap_time.clean_air_time - outcomes[attacker].lap_time.clean_air_time,
                outcomes[attacker].following_effect,
                attacker_pits=not isinstance(outcomes[attacker].action, StayOut),
                defender_pits=not isinstance(outcomes[defender].action, StayOut),
            )
        selected = director.resolve(attacker, defender, assessment)
        if assessment.eligible:
            apply = (config.passing.apply_successful_passes if selected.branch is PassBranch.PASS
                     else config.passing.apply_failed_passes)
            if apply:
                used.update((attacker, defender))
                battle = selected  # With three cars, at most one disjoint battle exists.
                if selected.branch is PassBranch.PASS:
                    order[index:index + 2] = [attacker, defender]
            else:
                selected = replace(selected, deferred_reason="DIAGNOSTIC_ONLY")
        elif assessment.exclusion is PassExclusion.ALREADY_BATTLED:
            selected = replace(selected, deferred_reason="ALREADY_BATTLED")
        selected_outcomes.append(selected)

    # Explicit comparison mode retains old diagnostic-only lap physics.
    if not config.passing.apply_successful_passes and not config.passing.apply_failed_passes:
        return outcomes, tuple(selected_outcomes), ()

    runners = [car for car in order if isinstance(outcomes[car].action, StayOut)]
    base_wear = {car: config.pace_mode_model(outcomes[car].action.mode).wear_increment_units for car in runners}
    pre = {car: outcomes[car].following_effect for car in runners}
    clean = {car: outcomes[car].lap_time.clean_air_time for car in runners}
    background = {car: outcomes[car].lap_time.background_traffic_loss for car in runners}
    pre_time = {car: fraction * (clean[car] + pre[car].time_loss - pre[car].close_range_time_gain + background[car])
                for car in runners}
    arrival = {car: elapsed[car] + pre_time[car] for car in runners}
    point = dict(arrival)
    pass_clock = None
    if battle:
        attacker, defender = battle.attacker_id, battle.defender_id
        if battle.branch is PassBranch.PASS:
            pass_clock = max(arrival[attacker], arrival[defender])
            point[attacker], point[defender] = pass_clock, pass_clock + track.pass_exit_gap_seconds
        else:
            point[attacker] += track.failed_attack_time_loss
            point[defender] += track.defending_time_loss

    event_point = dict(point)
    # Stop projected catch-ups from becoming unselected passes at the segment
    # boundary. If a successful new leader catches a third car, delay the pair
    # together to preserve its pass-exit gap. No extra passing draw is granted.
    passive_gap = track.minimum_successful_pass_gap_seconds
    for index in range(1, len(runners)):
        ahead, car = runners[index - 1:index + 1]
        if battle and battle.branch is PassBranch.PASS and (ahead, car) == (battle.attacker_id, battle.defender_id):
            continue
        delay = max(0.0, point[ahead] + passive_gap - point[car])
        point[car] += delay
        if battle and battle.branch is PassBranch.PASS and car == battle.attacker_id:
            point[battle.defender_id] += delay

    post = {}
    for index, car in enumerate(runners):
        ahead = runners[index - 1] if index else None
        post[car] = calculate_following_effect(
            track, RaceControlState.GREEN, base_wear[car], ahead,
            max(0.0, point[car] - point[ahead]) if ahead else None,
        )
    post_time = {car: remainder * (clean[car] + post[car].time_loss - post[car].close_range_time_gain + background[car])
                 for car in runners}
    finish = {car: point[car] + post_time[car] for car in runners}
    original_finish = dict(finish)
    failed_raw = None
    failed_blocking = 0.0
    for index in range(1, len(runners)):
        ahead, car = runners[index - 1:index + 1]
        minimum = passive_gap
        failed_pair = battle and battle.branch is PassBranch.NO_PASS and (ahead, car) == (battle.defender_id, battle.attacker_id)
        if failed_pair:
            minimum = track.minimum_failed_pass_gap_seconds
            failed_raw = finish[car] - finish[ahead]
        delay = max(0.0, finish[ahead] + minimum - finish[car])
        finish[car] += delay
        if failed_pair:
            failed_blocking = delay
        if battle and battle.branch is PassBranch.PASS and car == battle.attacker_id:
            finish[battle.defender_id] += delay

    resolved = dict(outcomes)
    field_timings = []
    for car in runners:
        exposure = fraction * pre[car].strength + remainder * post[car].strength
        wear = round(base_wear[car] * (1 + exposure * track.maximum_dirty_air_wear_increase))
        point_adjustment = point[car] - arrival[car]
        final_adjustment = finish[car] - original_finish[car]
        old = outcomes[car]
        resolved[car] = replace(
            old, lap_time=replace(
                old.lap_time,
                dirty_air_loss=fraction * pre[car].time_loss + remainder * post[car].time_loss,
                close_range_time_gain=fraction * pre[car].close_range_time_gain + remainder * post[car].close_range_time_gain,
                passing_timing_adjustment=point_adjustment + final_adjustment,
            ),
            wear_increment_units=wear,
            next_state=replace(old.next_state, effective_wear_units=states[car].effective_wear_units + wear),
        )
        field_timings.append(FieldCarTiming(
            car, pre[car], post[car], point_adjustment, final_adjustment, wear,
            point[car] - event_point[car],
        ))

    if battle:
        attacker, defender = battle.attacker_id, battle.defender_id
        applied = replace(battle, applied_to_classification=True)
        if battle.branch is PassBranch.PASS:
            timing = tuple(PassingCarTiming(
                car, pre[car], post[car], pre_time[car], post_time[car],
                point[car] - arrival[car], finish[car] - original_finish[car],
                resolved[car].wear_increment_units,
            ) for car in (attacker, defender))
            applied = replace(applied, successful_timing=SuccessfulPassTiming(
                fraction, track.pass_exit_gap_seconds, point[attacker],
                original_finish[defender] - original_finish[attacker],
                finish[defender] - finish[attacker], timing,
            ))
        else:
            applied = replace(applied, failed_timing=FailedPassTiming(
                failed_raw - track.failed_attack_time_loss + track.defending_time_loss,
                track.failed_attack_time_loss, failed_raw, failed_blocking,
                finish[attacker] - finish[defender], track.defending_time_loss,
            ))
        selected_outcomes = [applied if selected is battle else selected for selected in selected_outcomes]
    return resolved, tuple(selected_outcomes), tuple(field_timings)
