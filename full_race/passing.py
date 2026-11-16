"""Pass eligibility, branch selection, and inspectable resolution diagnostics.

Phase 5.8 resolves front-to-back three-car battles and obstruction. No new Attack action exists.
"""

import math
import random
from dataclasses import dataclass
from enum import Enum

from full_race.interactions import FollowingEffect
from full_race.models import (
    PassingMode, PassingParameters, RaceControlState, TrackInteractionParameters,
)


class PassBranch(str, Enum):
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    PASS = "PASS"
    NO_PASS = "NO_PASS"


class PassExclusion(str, Enum):
    DISABLED = "DISABLED"
    INTERACTIONS_DISABLED = "INTERACTIONS_DISABLED"
    NOT_GREEN = "NOT_GREEN"
    PITTING = "PITTING"
    OUTSIDE_RANGE = "OUTSIDE_RANGE"
    NO_OPPORTUNITY = "NO_OPPORTUNITY"
    ALREADY_BATTLED = "ALREADY_BATTLED"


@dataclass(frozen=True)
class PassingScore:
    """Time-equivalent score; pace already includes tires, wear, and mode."""

    clean_air_advantage: float
    close_range_benefit: float
    dirty_air_loss: float
    effective_difficulty: float
    difficulty_cost: float

    @property
    def total(self) -> float:
        return (self.clean_air_advantage + self.close_range_benefit
                - self.dirty_air_loss - self.difficulty_cost)


@dataclass(frozen=True)
class PassingAssessment:
    starting_gap: float
    exclusion: PassExclusion | None
    score: PassingScore | None = None
    probability: float = 0.0

    @property
    def eligible(self) -> bool:
        return self.exclusion is None


@dataclass(frozen=True)
class PassingCarTiming:
    car_id: str
    pre_following: FollowingEffect
    post_following: FollowingEffect
    pre_time: float
    post_time: float
    synchronization_loss: float
    minimum_gap_loss: float
    wear_increment_units: int


@dataclass(frozen=True)
class SuccessfulPassTiming:
    overtake_fraction: float
    exit_gap: float
    pass_clock: float
    raw_finishing_gap: float
    finishing_gap: float
    cars: tuple[PassingCarTiming, ...]


@dataclass(frozen=True)
class FailedPassTiming:
    projected_gap: float
    failed_attempt_loss: float
    raw_finishing_gap: float
    blocking_delay: float
    finishing_gap: float
    defending_loss: float = 0.0


@dataclass(frozen=True)
class FieldCarTiming:
    """Actual segment exposure and queue losses, including uninvolved cars."""

    car_id: str
    pre_following: FollowingEffect
    post_following: FollowingEffect
    point_adjustment: float
    finishing_obstruction: float
    wear_increment_units: int
    point_obstruction: float = 0.0


@dataclass(frozen=True)
class PassingOutcome:
    """Selected branch, with an explicit indication of actual application."""

    attacker_id: str
    defender_id: str
    assessment: PassingAssessment
    mode: PassingMode
    seed: int
    branch: PassBranch
    draw: float | None = None
    applied_to_classification: bool = False
    successful_timing: SuccessfulPassTiming | None = None
    deferred_reason: str | None = None
    failed_timing: FailedPassTiming | None = None


def passing_probability(score: float, parameters: PassingParameters) -> float:
    """Stable logistic: threshold gives 50%, scale sets the slope."""
    if not math.isfinite(score):
        raise ValueError("passing score must be finite")
    value = (score - parameters.score_threshold) / parameters.probability_scale
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def assess_pass(
    parameters: PassingParameters,
    track: TrackInteractionParameters,
    race_control: RaceControlState,
    starting_gap: float,
    clean_air_advantage: float,
    following: FollowingEffect,
    *,
    attacker_pits: bool = False,
    defender_pits: bool = False,
) -> PassingAssessment:
    """Evaluate an adjacent pair from the same start-of-lap snapshot.

    Ratings are equal. Collapse the three normalized track characteristics
    into their mean difficulty rather than adding separate overlapping bonuses.
    Background delay and pit loss are not passing ability and are excluded.
    """
    if not math.isfinite(starting_gap) or starting_gap < 0:
        raise ValueError("starting gap must be finite and non-negative")
    if not math.isfinite(clean_air_advantage):
        raise ValueError("clean-air advantage must be finite")
    exclusion = None
    if parameters.mode is PassingMode.DISABLED:
        exclusion = PassExclusion.DISABLED
    elif not track.enabled:
        exclusion = PassExclusion.INTERACTIONS_DISABLED
    elif race_control is not RaceControlState.GREEN:
        exclusion = PassExclusion.NOT_GREEN
    elif attacker_pits or defender_pits:
        exclusion = PassExclusion.PITTING
    elif starting_gap > track.attack_threshold_seconds:
        exclusion = PassExclusion.OUTSIDE_RANGE
    elif track.passing_opportunity_quality == 0:
        exclusion = PassExclusion.NO_OPPORTUNITY
    if exclusion is not None:
        return PassingAssessment(starting_gap, exclusion)
    difficulty = (
        track.overtaking_difficulty + track.defending_advantage
        + (1.0 - track.passing_opportunity_quality)
    ) / 3.0
    score = PassingScore(
        clean_air_advantage, following.close_range_time_gain,
        following.time_loss, difficulty,
        difficulty * parameters.difficulty_weight_seconds,
    )
    return PassingAssessment(starting_gap, None, score, passing_probability(score.total, parameters))


class PassingDirector:
    """Local passing random stream, independent of traffic and race control."""

    def __init__(self, parameters: PassingParameters) -> None:
        self.parameters = parameters
        self.reset()

    def reset(self) -> None:
        self._rng = random.Random(self.parameters.seed)

    def resolve(
        self, attacker_id: str, defender_id: str, assessment: PassingAssessment,
    ) -> PassingOutcome:
        draw = None
        branch = PassBranch.NOT_ELIGIBLE
        if assessment.eligible:
            if self.parameters.mode is PassingMode.STOCHASTIC:
                draw = self._rng.random()
                success = draw < assessment.probability
            elif self.parameters.mode is PassingMode.DETERMINISTIC:
                success = assessment.score.total > self.parameters.score_threshold
            else:
                raise ValueError("disabled passing cannot resolve an eligible assessment")
            branch = PassBranch.PASS if success else PassBranch.NO_PASS
        return PassingOutcome(
            attacker_id, defender_id, assessment, self.parameters.mode,
            self.parameters.seed, branch, draw,
        )
