"""Timing for an isolated eligible attempt selecting No Pass."""

from dataclasses import replace

from full_race.models import FullRaceConfig, StayOut
from full_race.passing import FailedPassTiming, PassBranch, PassingOutcome
from full_race.transitions import TransitionResult


def resolve_failed_pass(
    config: FullRaceConfig,
    selected: PassingOutcome,
    elapsed: dict[str, float],
    outcomes: dict[str, TransitionResult],
) -> tuple[dict[str, TransitionResult], PassingOutcome]:
    """Add attempt/blocking losses once, preserving the leader's result and wear.

    Baseline lap times already contain all tire, pace, following, proximity,
    and background effects. Probability selects the branch, not its gap.
    """
    if not selected.assessment.eligible or selected.branch is not PassBranch.NO_PASS:
        raise ValueError("failed timing requires an eligible No Pass branch")
    attacker, defender = selected.attacker_id, selected.defender_id
    if any(not isinstance(outcomes[car].action, StayOut) for car in (attacker, defender)):
        raise ValueError("failed pass participants must stay out")
    old = outcomes[attacker]
    projected = (elapsed[attacker] - elapsed[defender]
                 + old.immediate_time - outcomes[defender].immediate_time)
    attempt_loss = config.track_interactions.failed_attack_time_loss
    raw_gap = projected + attempt_loss
    gap = max(config.track_interactions.minimum_failed_pass_gap_seconds, raw_gap)
    blocking = gap - raw_gap
    resolved = dict(outcomes)
    resolved[attacker] = replace(old, lap_time=replace(
        old.lap_time,
        passing_timing_adjustment=old.lap_time.passing_timing_adjustment + attempt_loss + blocking,
    ))
    timing = FailedPassTiming(projected, attempt_loss, raw_gap, blocking, gap)
    return resolved, replace(selected, applied_to_classification=True, failed_timing=timing)
