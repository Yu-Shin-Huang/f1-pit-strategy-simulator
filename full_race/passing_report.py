"""Probability audits, readable passing logs, and exact in-memory race replay."""

import math
from full_race.seeding import seed_metadata
from dataclasses import dataclass, fields

from full_race.models import FullRaceConfig, PassingMode, SelectStartingTire
from full_race.multi_car_environment import CarEntry, MultiCarLapResult, MultiCarRaceEnvironment
from full_race.passing import PassBranch, passing_probability


def validate_passing_probabilities(config: FullRaceConfig, lap: MultiCarLapResult) -> None:
    """Check existing score mapping/selection without sampling or changing state."""
    for selected in lap.passing_outcomes:
        assessment = selected.assessment
        prefix = f'lap {lap.completed_lap}, {selected.attacker_id} vs {selected.defender_id}'
        if selected.mode is not config.passing.mode or selected.seed != seed_metadata(config).passing:
            raise ValueError(f'{prefix}: passing mode/seed mismatch')
        if not assessment.eligible:
            if (assessment.probability != 0 or selected.draw is not None
                    or selected.branch is not PassBranch.NOT_ELIGIBLE or selected.applied_to_classification):
                raise ValueError(f'{prefix}: excluded pair must have zero probability and no draw/application')
            continue
        if assessment.score is None:
            raise ValueError(f'{prefix}: eligible pair has no score')
        expected = passing_probability(assessment.score.total, config.passing)
        if not math.isclose(assessment.probability, expected, rel_tol=0, abs_tol=1e-12):
            raise ValueError(f'{prefix}: probability does not match logistic score mapping')
        if selected.mode is PassingMode.STOCHASTIC:
            if selected.draw is None or not 0 <= selected.draw < 1:
                raise ValueError(f'{prefix}: stochastic attempt needs a draw in [0, 1)')
            success = selected.draw < assessment.probability
        elif selected.mode is PassingMode.DETERMINISTIC:
            if selected.draw is not None:
                raise ValueError(f'{prefix}: deterministic selection must not draw')
            success = assessment.score.total > config.passing.score_threshold
        else:
            raise ValueError(f'{prefix}: disabled passing cannot select an eligible branch')
        if selected.branch is not (PassBranch.PASS if success else PassBranch.NO_PASS):
            raise ValueError(f'{prefix}: branch disagrees with the selection rule')


def format_passing_lap(config: FullRaceConfig, lap: MultiCarLapResult) -> str:
    """Authoritative log for inspection; this is not an expanded team observation."""
    validate_passing_probabilities(config, lap)
    names = {car.car_id: car.display_name for car in lap.starting_classification.ordered_cars}
    def name(car_id):
        return names[car_id] if car_id else 'clean air'
    status = lap.car_results[0].record.race_control_state.value
    lines = [f'Lap {lap.completed_lap} | {status} | passing={config.passing.mode.value} | seed={seed_metadata(config).passing}',
             f'  Start: {" -> ".join(name(car.car_id) for car in lap.starting_classification.ordered_cars)}',
             f'  Logistic threshold={config.passing.score_threshold:.3f}, scale={config.passing.probability_scale:.3f}; '
             f'passing point={config.track_interactions.primary_overtake_point_fraction:.0%}']
    if config.passing.mode is PassingMode.DETERMINISTIC:
        lines.append('  Deterministic selection uses score > threshold; probability is a logistic reference, not a random draw.')
    if not lap.passing_outcomes:
        lines.append('  No passing evaluations (passing disabled).')
    for selected in lap.passing_outcomes:
        assessment = selected.assessment
        lines.append(f'  {name(selected.attacker_id)} vs {name(selected.defender_id)} | starting gap={assessment.starting_gap:.3f} s')
        if not assessment.eligible:
            lines.append(f'    Excluded: {assessment.exclusion.value}; P(pass)=0%; draw=none; branch={selected.branch.value}')
            continue
        score = assessment.score
        lines.append(f'    Score={score.total:+.6f}: pace {score.clean_air_advantage:+.6f} '
                     f'+ proximity {score.close_range_benefit:.6f} - dirty air {score.dirty_air_loss:.6f} '
                     f'- difficulty cost {score.difficulty_cost:.6f} (normalized difficulty {score.effective_difficulty:.6f})')
        draw = 'none' if selected.draw is None else f'{selected.draw:.6f}'
        status = 'APPLIED' if selected.applied_to_classification else f'DIAGNOSTIC ({selected.deferred_reason or "unapplied"})'
        lines.append(f'    P(pass)={assessment.probability:.3%}; draw={draw} => {selected.branch.value} [{status}]')
        if selected.successful_timing:
            timing = selected.successful_timing
            lines.append(f'    Pass point={timing.overtake_fraction:.0%}; exit gap={timing.exit_gap:.3f} s; '
                         f'raw finish gap={timing.raw_finishing_gap:.3f} s; final pair gap={timing.finishing_gap:.3f} s')
        if selected.failed_timing:
            timing = selected.failed_timing
            lines.append(f'    Projected gap={timing.projected_gap:.3f} s; attacker loss={timing.failed_attempt_loss:.3f} s; '
                         f'defender loss={timing.defending_loss:.3f} s; raw gap={timing.raw_finishing_gap:.3f} s; '
                         f'final blocking={timing.blocking_delay:.3f} s; final pair gap={timing.finishing_gap:.3f} s')
    for timing in lap.interaction_timings:
        lines.append(f'  Exposure {name(timing.car_id)}: {name(timing.pre_following.car_ahead_id)} '
                     f'-> {name(timing.post_following.car_ahead_id)}; point adjustment={timing.point_adjustment:.3f} s '
                     f'(point obstruction={timing.point_obstruction:.3f} s); '
                     f'finish obstruction={timing.finishing_obstruction:.3f} s; wear increment={timing.wear_increment_units}')
    for car in lap.car_results:
        record = car.record
        lines.append(f'  Timing {name(car.car_id)}: lap={record.total_time:.3f} s; cumulative={record.cumulative_time:.3f} s; '
                     f'passing adjustment={record.time_breakdown.passing_timing_adjustment:.3f} s; '
                     f'background={record.time_breakdown.background_traffic_loss:.3f} s; '
                     f'wear={record.resulting_state.effective_wear_units}; tire age={record.resulting_state.current_tire_age}')
    lines.append('  Finish: ' + ' -> '.join(name(car.car_id) for car in lap.ending_classification.ordered_cars))
    lines.append('  Gaps ahead: ' + ', '.join(f'{name(car.car_id)} {car.gap_to_car_ahead:.3f} s'
                                            for car in lap.ending_classification.ordered_cars[1:]))
    return '\n'.join(lines)


@dataclass(frozen=True)
class PassingReplayVerification:
    verified_laps: int
    complete_race: bool
    eligible_attempts: int
    applied_battles: int
    final_order: tuple[str, ...]


def verify_passing_replay(
    config: FullRaceConfig,
    entries: tuple[CarEntry, ...],
    starting_tires: dict[str, SelectStartingTire],
    history: tuple[MultiCarLapResult, ...],
) -> PassingReplayVerification:
    """Replay executed joint actions, not controller reasoning, in a fresh environment.

    Compares every lap field exactly: draws, branches, timing, wear, classification,
    and filtered observations. The caller retains the configuration and action
    history in memory; persistent artifact export is outside this focused phase.
    """
    if not history:
        raise ValueError('replay requires at least one recorded lap')
    replay = MultiCarRaceEnvironment(config, entries)
    replay.reset(starting_tires)
    for index, expected in enumerate(history, start=1):
        if expected.completed_lap != index:
            raise ValueError('replay history must be a contiguous prefix starting on lap 1')
        validate_passing_probabilities(config, expected)
        actions = {car.car_id: car.record.action for car in expected.car_results}
        actual = replay.step(actions)
        for field in fields(MultiCarLapResult):
            if getattr(actual, field.name) != getattr(expected, field.name):
                raise ValueError(f'replay mismatch on lap {index}: {field.name}')
    return PassingReplayVerification(
        len(history), replay.finished,
        sum(selected.assessment.eligible for lap in history for selected in lap.passing_outcomes),
        sum(selected.applied_to_classification for lap in history for selected in lap.passing_outcomes),
        tuple(car.car_id for car in replay.state.classification.ordered_cars),
    )
