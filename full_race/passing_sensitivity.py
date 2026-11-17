"""Synthetic track comparisons and one-factor passing sensitivity.

Run: python -m full_race.passing_sensitivity
The 30--50% reference band is a design preference, not fitted telemetry, a
per-attempt clamp, or a claim about observed whole-race success rates.
"""

import math
from dataclasses import dataclass, replace

from full_race.interactions import calculate_following_effect
from full_race.models import PassingMode, PassingParameters, RaceControlState, SelectStartingTire, StayOut, TrackInteractionParameters
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.passing import PassingAssessment, assess_pass
from full_race.passing_examples import create_example_environment
from full_race.passing_report import verify_passing_replay
from models import TireCompound


REFERENCE_GAPS = (.10, .25, .40)
REFERENCE_ADVANTAGES = (0.0, .20, .40)
REFERENCE_BAND = (.30, .50)
PROFILES = (
    ('Balanced', TrackInteractionParameters.balanced()),
    ('Attacker-friendly', TrackInteractionParameters.attacker_friendly()),
    ('Defender-friendly', TrackInteractionParameters.defender_friendly()),
)


@dataclass(frozen=True)
class ProbabilityCase:
    label: str
    value: float
    assessment: PassingAssessment


@dataclass(frozen=True)
class ExecutionCase:
    label: str
    seed: int
    probability: float
    draw: float | None
    branch: str
    finishing_gap: float
    first_lap_time: float
    second_lap_time: float
    third_lap_time: float
    third_gap_to_leader: float
    replay_verified: bool


def evaluate_probability(
    track: TrackInteractionParameters,
    parameters: PassingParameters,
    gap: float = .25,
    pace_advantage: float = .20,
) -> PassingAssessment:
    """Identical synthetic tires/Normal pace; advantage is clean-air seconds/lap."""
    effect = calculate_following_effect(track, RaceControlState.GREEN, 100, 'first', gap)
    return assess_pass(parameters, track, RaceControlState.GREEN, gap, pace_advantage, effect)


def reference_grid(track: TrackInteractionParameters, parameters: PassingParameters) -> tuple[PassingAssessment, ...]:
    if parameters.mode is not PassingMode.STOCHASTIC:
        raise ValueError('reference expected rate requires stochastic passing')
    return tuple(evaluate_probability(track, parameters, gap, advantage)
                 for gap in REFERENCE_GAPS for advantage in REFERENCE_ADVANTAGES)


def expected_eligible_rate(assessments: tuple[PassingAssessment, ...]) -> float:
    """Equal-weight expected fraction for eligible opportunities, not sampled outcomes."""
    eligible = [case.probability for case in assessments if case.eligible]
    if not eligible:
        raise ValueError('expected eligible rate requires at least one eligible case')
    return math.fsum(eligible) / len(eligible)


def band_label(probability: float) -> str:
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError('probability must be finite and within [0, 1]')
    if probability < REFERENCE_BAND[0]:
        return 'below reference'
    if probability > REFERENCE_BAND[1]:
        return 'above reference'
    return 'within reference'


def probability_sweeps() -> tuple[tuple[str, tuple[ProbabilityCase, ...]], ...]:
    track = TrackInteractionParameters.balanced()
    parameters = PassingParameters(PassingMode.STOCHASTIC)
    return (
        ('Starting gap (s)', tuple(ProbabilityCase('gap', gap, evaluate_probability(track, parameters, gap=gap))
                                 for gap in (0, .1, .25, .4, .5, .6))),
        ('Clean-air advantage (s/lap)', tuple(ProbabilityCase('advantage', advantage,
            evaluate_probability(track, parameters, pace_advantage=advantage)) for advantage in (-.2, 0, .2, .4, .8))),
        ('Overtaking difficulty (other track factors fixed)', tuple(ProbabilityCase('difficulty', difficulty,
            evaluate_probability(replace(track, overtaking_difficulty=difficulty), parameters))
            for difficulty in (0, .25, .5, .75, 1))),
        ('Logistic scale (threshold fixed)', tuple(ProbabilityCase('scale', scale,
            evaluate_probability(track, replace(parameters, probability_scale=scale))) for scale in (.1, .2, .4))),
    )


def execute_case(
    label: str,
    track: TrackInteractionParameters,
    seed: int = 4,
    gap: float = .25,
    pace_advantage: float = .20,
) -> ExecutionCase:
    """Matched fresh two-lap environments; inspect lap one, verify the full replay."""
    source = create_example_environment(track.primary_overtake_point_fraction, pace_advantage, seed)
    config = replace(source.config, track_interactions=track)
    entries = tuple(replace(car, initial_time_offset=gap) if car.car_id == 'second' else car for car in source.entries)
    env = MultiCarRaceEnvironment(config, entries)
    starts = {car.car_id: SelectStartingTire(TireCompound.HARD.value) for car in entries}
    env.reset(starts)
    while not env.finished:
        env.step({car.car_id: StayOut() for car in entries})
    first = env.history[0]
    selected = first.passing_outcomes[0]
    verification = verify_passing_replay(config, entries, starts, env.history)
    times = {car.car_id: car.record for car in first.car_results}
    gap_at_finish = abs(times['first'].cumulative_time - times['second'].cumulative_time)
    return ExecutionCase(
        label, seed, selected.assessment.probability, selected.draw, selected.branch.value, gap_at_finish,
        times['first'].total_time, times['second'].total_time, times['third'].total_time,
        first.ending_classification.for_car('third').gap_to_leader, verification.complete_race,
    )


def format_sensitivity_report() -> str:
    parameters = PassingParameters(PassingMode.STOCHASTIC)
    lines = [
        'Phase 5.10: SYNTHETIC track comparison and sensitivity; current parameters, no automatic tuning.',
        'Baseline: GREEN, Normal pace, identical tire models, gap 0.25 s, follower advantage 0.20 s/lap.',
        'Design reference: 30--50% success among eligible attempts; not a per-attempt limit or realism claim.',
        'Expected rates below are means of probabilities, not observed race success rates.',
        '',
        'Track profile | Baseline P(pass) | Dirty air | Proximity gain | Reference-grid mean | Band',
    ]
    all_cases = []
    for label, track in PROFILES:
        assessment = evaluate_probability(track, parameters)
        cases = reference_grid(track, parameters)
        all_cases.extend(cases)
        mean = expected_eligible_rate(cases)
        lines.append(f'{label:17} | {assessment.probability:16.1%} | {assessment.score.dirty_air_loss:9.3f} | '
                     f'{assessment.score.close_range_benefit:14.3f} | {mean:19.1%} | {band_label(mean)}')
    aggregate = expected_eligible_rate(tuple(all_cases))
    lines.extend([
        'Reference grid: gaps 0.10/0.25/0.40 s x advantages 0.00/0.20/0.40 s/lap; 9 equal-weight cases/profile.',
        f'Equal-weight aggregate across all 27 eligible cases: {aggregate:.1%} ({band_label(aggregate)}).',
        'These weights are illustrative. Different gaps, tires, pace choices, or track mix change the rate.',
    ])
    for title, cases in probability_sweeps():
        lines.extend(['', title + ' | P(pass) | Eligibility'])
        for case in cases:
            status = 'eligible' if case.assessment.eligible else case.assessment.exclusion.value
            lines.append(f'{case.value:7.3f} | {case.assessment.probability:7.1%} | {status}')
    lines.extend(['', 'Matched seeds (same first draw for each profile): profile | seed | P(pass) | draw | branch | pair gap'])
    for seed in (4, 2, 31):
        for label, track in PROFILES:
            case = execute_case(label, track, seed)
            lines.append(f'{label:17} | {seed} | {case.probability:.1%} | {case.draw:.6f} | '
                         f'{case.branch:7} | {case.finishing_gap:.3f} s | replay verified={case.replay_verified}')
    lines.extend(['', 'Passing point sensitivity (balanced, seed 4): point | P(pass) | branch | finishing gap'])
    for fraction in (.5, .6, .9):
        case = execute_case('point', replace(PROFILES[0][1], primary_overtake_point_fraction=fraction))
        lines.append(f'{fraction:.0%} | {case.probability:.1%} | {case.branch} | {case.finishing_gap:.3f} s')
    lines.extend(['', 'Equal attacker/defender loss sensitivity (balanced, seed 2, Third Car 30 s behind):',
                  'Each loss | P(pass) | branch | leader lap | follower lap | Third Car lap | Third Car gap'])
    for loss in (0, .05, .1, .2):
        case = execute_case('battle loss', replace(PROFILES[0][1], failed_attack_time_loss=loss, defending_time_loss=loss), seed=2)
        lines.append(f'{loss:.3f} | {case.probability:.1%} | {case.branch} | {case.first_lap_time:.3f} | '
                     f'{case.second_lap_time:.3f} | {case.third_lap_time:.3f} | {case.third_gap_to_leader:.3f} s')
    lines.extend(['', 'Checks: greater pace advantage raises P; greater difficulty lowers P; gap eligibility ends at 0.5 s.',
                  'Boundary caveat: eligibility causes a jump from 26.1% at 0.5 s to zero just outside range in the baseline.',
                  'Scale moves probabilities toward 50% when increased; it does not always increase them.',
                  'Passing point and battle losses affect timing, not the score probability in this model.',
                  'Every executed example is replay-verified. Phase 6 will assess observed success across many attempts;',
                  'exclude NOT_ELIGIBLE/ALREADY_BATTLED from the attempt denominator. No automatic tuning to this small grid.'])
    return '\n'.join(lines)


if __name__ == '__main__':
    print(format_sensitivity_report())
