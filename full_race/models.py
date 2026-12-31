"""Immutable models for the deterministic full-race strategy planner.

It contains shared configuration, planning state, tire inventory, car
performance, driver modes, and legal actions. Lap physics and state
transitions remain in their dedicated modules.
"""

import math
from dataclasses import dataclass, field
from enum import Enum

from models import TireCompound
from full_race.uncertainty import PhysicsUncertaintyParameters


WEAR_UNITS_PER_NORMAL_LAP = 100


class DriverPaceMode(str, Enum):
    CONSERVE = "Conserve"
    NORMAL = "Normal"
    PUSH = "Push"


class RaceControlState(str, Enum):
    """Public race-control condition active for one complete racing lap."""

    GREEN = "GREEN"
    VSC = "VSC"
    SAFETY_CAR = "SAFETY_CAR"


class RaceControlMode(str, Enum):
    SCRIPTED = "SCRIPTED"
    MARKOV = "MARKOV"


@dataclass(frozen=True)
class RaceControlEvent:
    """Environment-private deterministic deployment schedule entry."""

    start_lap: int
    state: RaceControlState
    duration_laps: int

    def __post_init__(self) -> None:
        if isinstance(self.start_lap, bool) or not isinstance(self.start_lap, int):
            raise ValueError("race-control start_lap must be an integer")
        if self.start_lap < 1:
            raise ValueError("race-control start_lap must be positive")
        if not isinstance(self.state, RaceControlState):
            raise TypeError("race-control state must be a RaceControlState")
        if self.state is RaceControlState.GREEN:
            raise ValueError("GREEN periods are implicit and must not be scheduled")
        if (
            isinstance(self.duration_laps, bool)
            or not isinstance(self.duration_laps, int)
            or self.duration_laps < 1
        ):
            raise ValueError("race-control duration_laps must be a positive integer")

    @property
    def end_lap(self) -> int:
        return self.start_lap + self.duration_laps - 1


@dataclass(frozen=True)
class RaceControlStatus:
    """Public status at the start of a lap, before team decisions."""

    state: RaceControlState = RaceControlState.GREEN
    laps_elapsed: int = 0
    ending_this_lap: bool = False
    is_restart: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.state, RaceControlState):
            raise TypeError("race-control state must be a RaceControlState")
        if isinstance(self.laps_elapsed, bool) or not isinstance(
            self.laps_elapsed, int
        ):
            raise TypeError("race-control laps_elapsed must be an integer")
        if not isinstance(self.ending_this_lap, bool) or not isinstance(
            self.is_restart, bool
        ):
            raise TypeError("race-control flags must be boolean")
        if self.laps_elapsed < 0:
            raise ValueError("race-control lap count must be non-negative")
        if self.state is RaceControlState.GREEN and self.laps_elapsed:
            raise ValueError("GREEN status cannot have controlled laps")
        if self.state is RaceControlState.GREEN and self.ending_this_lap:
            raise ValueError("GREEN status cannot end this lap")
        if self.state is not RaceControlState.GREEN and self.is_restart:
            raise ValueError("only a GREEN lap can be a restart")


@dataclass(frozen=True)
class MarkovRaceControlParameters:
    """Probabilities for the next-lap race-control Markov process."""

    green_to_vsc: float = 0.010
    green_to_safety_car: float = 0.015
    vsc_continue_by_lap: tuple[float, ...] = (0.30, 0.0)
    vsc_to_safety_car: float = 0.0
    safety_car_continue_by_lap: tuple[float, ...] = (0.90, 5 / 9, 0.30, 0.0)

    def __post_init__(self) -> None:
        if self.green_to_vsc + self.green_to_safety_car > 1:
            raise ValueError("GREEN transition probabilities exceed one")
        sequences = (
            self.vsc_continue_by_lap,
            self.safety_car_continue_by_lap,
        )
        if any(not sequence for sequence in sequences):
            raise ValueError("controlled-state continuation probabilities are required")
        values = (
            self.green_to_vsc,
            self.green_to_safety_car,
            self.vsc_to_safety_car,
            *self.vsc_continue_by_lap,
            *self.safety_car_continue_by_lap,
        )
        if not all(math.isfinite(value) and 0 <= value <= 1 for value in values):
            raise ValueError("race-control probabilities must be in [0, 1]")
        if any(
            probability + self.vsc_to_safety_car > 1
            for probability in self.vsc_continue_by_lap
        ):
            raise ValueError("VSC transition probabilities exceed one")
        object.__setattr__(self, "vsc_continue_by_lap", tuple(self.vsc_continue_by_lap))
        object.__setattr__(
            self,
            "safety_car_continue_by_lap",
            tuple(self.safety_car_continue_by_lap),
        )

    @classmethod
    def from_duration_distributions(cls, *, green_to_vsc=0.010,
                                    green_to_safety_car=0.015,
                                    vsc_durations=(0.70, 0.30),
                                    safety_car_durations=(0.10, 0.40, 0.35, 0.15)):
        """PMF entry i is P(duration=i+1 laps); disable escalation.

        Convert to conditional survival probabilities shared by sampling and
        public continuation forecasts. The final zero bounds the duration.
        """
        def survival(values):
            values = tuple(values)
            if (not values or any(not math.isfinite(p) or p < 0 for p in values)
                    or not math.isclose(math.fsum(values), 1.0, abs_tol=1e-12, rel_tol=0)):
                raise ValueError("duration probabilities must be nonnegative and sum to one")
            return tuple(math.fsum(values[i+1:]) / math.fsum(values[i:])
                         if math.fsum(values[i:]) else 0.0 for i in range(len(values)))
        return cls(green_to_vsc, green_to_safety_car, survival(vsc_durations),
                   0.0, survival(safety_car_durations))


@dataclass(frozen=True)
class VSCParameters:
    """Synthetic, track-configurable physics used during a full VSC lap."""

    lap_time_delta: float = 30.0
    tire_wear_multiplier: float = 0.50
    pit_loss_multiplier: float = 0.60

    def __post_init__(self) -> None:
        values = (
            self.lap_time_delta,
            self.tire_wear_multiplier,
            self.pit_loss_multiplier,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("VSC parameters must be finite")
        if self.lap_time_delta < 0:
            raise ValueError("VSC lap-time delta must be non-negative")
        if not 0 < self.tire_wear_multiplier <= 1:
            raise ValueError("VSC tire-wear multiplier must be in (0, 1]")
        if not 0 <= self.pit_loss_multiplier <= 1:
            raise ValueError("VSC pit-loss multiplier must be in [0, 1]")


@dataclass(frozen=True)
class SafetyCarParameters:
    """Synthetic timing, wear, pit, and queue behavior under Safety Car."""

    lap_time_delta: float = 45.0
    tire_wear_multiplier: float = 0.25
    pit_loss_multiplier: float = 0.50
    compression_remaining_fraction: float = 0.35
    queue_gap: float = 0.50

    def __post_init__(self) -> None:
        values = (
            self.lap_time_delta,
            self.tire_wear_multiplier,
            self.pit_loss_multiplier,
            self.compression_remaining_fraction,
            self.queue_gap,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Safety Car parameters must be finite")
        if self.lap_time_delta < 0 or self.queue_gap < 0:
            raise ValueError("Safety Car time delta and queue gap must be non-negative")
        if not 0 < self.tire_wear_multiplier <= 1:
            raise ValueError("Safety Car tire-wear multiplier must be in (0, 1]")
        if not 0 <= self.pit_loss_multiplier <= 1:
            raise ValueError("Safety Car pit-loss multiplier must be in [0, 1]")
        if not 0 <= self.compression_remaining_fraction <= 1:
            raise ValueError("Safety Car compression fraction must be in [0, 1]")


class PassingMode(str, Enum):
    DISABLED = "DISABLED"
    DETERMINISTIC = "DETERMINISTIC"
    STOCHASTIC = "STOCHASTIC"


@dataclass(frozen=True)
class PassingParameters:
    """Synthetic scoring, sampling, and branch/field application settings."""

    mode: PassingMode = PassingMode.DISABLED
    seed: int = 0
    score_threshold: float = 0.0
    probability_scale: float = 0.2
    difficulty_weight_seconds: float = 0.5
    apply_successful_passes: bool = True
    apply_failed_passes: bool = True
    resolve_three_car_interactions: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.mode, PassingMode):
            raise TypeError("passing mode must be PassingMode")
        if not isinstance(self.apply_successful_passes, bool):
            raise TypeError("apply_successful_passes must be boolean")
        if not isinstance(self.apply_failed_passes, bool):
            raise TypeError("apply_failed_passes must be boolean")
        if not isinstance(self.resolve_three_car_interactions, bool):
            raise TypeError("resolve_three_car_interactions must be boolean")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("passing seed must be an integer")
        if not all(math.isfinite(value) for value in (
            self.score_threshold, self.probability_scale, self.difficulty_weight_seconds,
        )):
            raise ValueError("passing score parameters must be finite")
        if self.probability_scale <= 0:
            raise ValueError("passing probability scale must be positive")
        if self.difficulty_weight_seconds < 0:
            raise ValueError("passing difficulty weight must be non-negative")


@dataclass(frozen=True)
class BackgroundTrafficParameters:
    """Synthetic unmodeled-car delay on the GREEN lap after a GREEN stop."""

    enabled: bool = False
    probability: float = 0.30
    delay_seconds: float = 0.80
    seed: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be boolean")
        if not math.isfinite(self.probability) or not 0 <= self.probability <= 1:
            raise ValueError("traffic probability must be finite and between zero and one")
        if not math.isfinite(self.delay_seconds) or self.delay_seconds < 0:
            raise ValueError("traffic delay must be finite and non-negative")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("traffic seed must be an integer")


@dataclass(frozen=True)
class TrackInteractionParameters:
    """Public circuit characteristics for later traffic and passing physics."""

    enabled: bool = False
    following_threshold_seconds: float = 2.0
    # Automatic close-range benefit; no separate Attack action.
    attack_threshold_seconds: float = 0.5
    maximum_dirty_air_time_loss: float = 0.30
    maximum_dirty_air_wear_increase: float = 0.10
    attack_time_gain: float = 0.25
    failed_attack_time_loss: float = 0.10
    defending_time_loss: float = 0.10
    overtaking_difficulty: float = 0.50
    defending_advantage: float = 0.20
    passing_opportunity_quality: float = 0.60
    primary_overtake_point_fraction: float = 0.60
    pass_exit_gap_seconds: float = 0.20
    minimum_failed_pass_gap_seconds: float = 0.15
    minimum_successful_pass_gap_seconds: float = 0.01

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("track interaction enabled flag must be boolean")
        values = (
            self.following_threshold_seconds,
            self.attack_threshold_seconds,
            self.maximum_dirty_air_time_loss,
            self.maximum_dirty_air_wear_increase,
            self.attack_time_gain,
            self.failed_attack_time_loss,
            self.defending_time_loss,
            self.overtaking_difficulty,
            self.defending_advantage,
            self.passing_opportunity_quality,
            self.primary_overtake_point_fraction,
            self.pass_exit_gap_seconds,
            self.minimum_failed_pass_gap_seconds,
            self.minimum_successful_pass_gap_seconds,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("track interaction parameters must be finite")
        if self.following_threshold_seconds <= 0:
            raise ValueError("following threshold must be positive")
        if not 0 < self.attack_threshold_seconds <= self.following_threshold_seconds:
            raise ValueError("attack threshold must be positive and within following range")
        nonnegative = (
            self.defending_time_loss,
            self.maximum_dirty_air_time_loss,
            self.maximum_dirty_air_wear_increase,
            self.attack_time_gain,
            self.failed_attack_time_loss,
            self.pass_exit_gap_seconds,
        )
        if any(value < 0 for value in nonnegative):
            raise ValueError("track interaction losses, gains, and gaps must be non-negative")
        normalized = (
            self.maximum_dirty_air_wear_increase,
            self.overtaking_difficulty,
            self.defending_advantage,
            self.passing_opportunity_quality,
            self.primary_overtake_point_fraction,
        )
        if any(not 0 <= value <= 1 for value in normalized):
            raise ValueError("normalized track interaction parameters must be in [0, 1]")
        if self.minimum_failed_pass_gap_seconds <= 0:
            raise ValueError("minimum failed-pass gap must be positive")
        if self.minimum_successful_pass_gap_seconds <= 0:
            raise ValueError("minimum successful-pass gap must be positive")

    @classmethod
    def disabled(cls) -> "TrackInteractionParameters":
        return cls(enabled=False)

    @classmethod
    def balanced(cls) -> "TrackInteractionParameters":
        return cls(enabled=True)

    @classmethod
    def attacker_friendly(cls) -> "TrackInteractionParameters":
        return cls(
            enabled=True,
            maximum_dirty_air_time_loss=0.18,
            maximum_dirty_air_wear_increase=0.06,
            attack_time_gain=0.40,
            overtaking_difficulty=0.25,
            defending_advantage=0.10,
            passing_opportunity_quality=0.85,
            primary_overtake_point_fraction=0.50,
        )

    @classmethod
    def defender_friendly(cls) -> "TrackInteractionParameters":
        return cls(
            enabled=True,
            following_threshold_seconds=2.5,
            # About 20% P(pass) at gap=.25 s and clean-air advantage=.20 s/lap.
            maximum_dirty_air_time_loss=0.245,
            maximum_dirty_air_wear_increase=0.15,
            attack_time_gain=0.15,
            overtaking_difficulty=0.80,
            defending_advantage=0.45,
            passing_opportunity_quality=0.25,
            primary_overtake_point_fraction=0.75,
        )


@dataclass(frozen=True)
class PaceModeModel:
    """Immediate pace and future tire-wear effect of one driver mode."""

    mode: DriverPaceMode
    lap_time_adjustment: float
    wear_increment_units: int

    def __post_init__(self) -> None:
        if not math.isfinite(self.lap_time_adjustment):
            raise ValueError("pace-mode time adjustment must be finite")
        if (
            isinstance(self.wear_increment_units, bool)
            or not isinstance(self.wear_increment_units, int)
            or self.wear_increment_units <= 0
        ):
            raise ValueError("pace-mode wear increment must be a positive integer")


def normal_pace_mode_models() -> tuple[PaceModeModel, ...]:
    """Compatibility profile that permits only the existing Normal action."""
    return (PaceModeModel(DriverPaceMode.NORMAL, 0.0, 100),)


def standard_pace_mode_models() -> tuple[PaceModeModel, ...]:
    """Synthetic three-mode profile for controlled strategy experiments."""
    return (
        PaceModeModel(DriverPaceMode.CONSERVE, 0.25, 80),
        PaceModeModel(DriverPaceMode.NORMAL, 0.0, 100),
        PaceModeModel(DriverPaceMode.PUSH, -0.20, 130),
    )


@dataclass(frozen=True)
class CarPerformanceParameters:
    """Deterministic characteristics of one car in clean air."""

    clean_air_pace_offset: float = 0.0
    degradation_multiplier: float = 1.0
    warmup_multiplier: float = 1.0

    def __post_init__(self) -> None:
        values = (
            self.clean_air_pace_offset,
            self.degradation_multiplier,
            self.warmup_multiplier,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("car performance parameters must be finite")
        if self.degradation_multiplier <= 0 or self.warmup_multiplier <= 0:
            raise ValueError("car performance multipliers must be positive")

    @property
    def is_neutral(self) -> bool:
        return self == CarPerformanceParameters()


@dataclass(frozen=True)
class CompoundModel:
    """Performance assumptions for one dry tire compound."""

    compound: TireCompound
    pace_offset: float
    alpha: float
    beta: float
    warmup_profile: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "warmup_profile", tuple(self.warmup_profile))
        if self.alpha < 0 or self.beta < 0:
            raise ValueError("tire degradation coefficients must be non-negative")
        if any(penalty < 0 for penalty in self.warmup_profile):
            raise ValueError("tire warm-up penalties must be non-negative")


@dataclass(frozen=True, order=True)
class TireSet:
    """One physical tire set that can be selected at most once."""

    set_id: str
    compound: TireCompound
    initial_age: int = 0
    available: bool = True

    def __post_init__(self) -> None:
        if not self.set_id.strip():
            raise ValueError("tire set_id must not be empty")
        if self.initial_age < 0:
            raise ValueError("tire initial_age must be non-negative")

    @property
    def is_new(self) -> bool:
        return self.initial_age == 0


@dataclass(frozen=True)
class TireInventory:
    """Canonical, immutable collection suitable for a DP cache key."""

    sets: tuple[TireSet, ...]

    def __post_init__(self) -> None:
        ordered = tuple(sorted(self.sets, key=lambda tire: tire.set_id))
        identifiers = tuple(tire.set_id for tire in ordered)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("tire set IDs must be unique")
        object.__setattr__(self, "sets", ordered)

    def contains(self, set_id: str) -> bool:
        return any(tire.set_id == set_id for tire in self.sets)

    def get(self, set_id: str) -> TireSet:
        for tire in self.sets:
            if tire.set_id == set_id:
                return tire
        raise KeyError(f"unknown tire set: {set_id}")

    def without(self, set_id: str) -> "TireInventory":
        if not self.contains(set_id):
            raise KeyError(f"unknown tire set: {set_id}")
        return TireInventory(tuple(tire for tire in self.sets if tire.set_id != set_id))


@dataclass(frozen=True)
class RaceRules:
    minimum_distinct_dry_compounds: int = 2
    maximum_stops: int = 3
    allow_same_compound_stint: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.minimum_distinct_dry_compounds <= len(TireCompound):
            raise ValueError("minimum distinct compounds is outside the valid range")
        if self.maximum_stops < 0:
            raise ValueError("maximum_stops must be non-negative")
        if self.maximum_stops + 1 < self.minimum_distinct_dry_compounds:
            raise ValueError("maximum_stops cannot satisfy the compound requirement")


@dataclass(frozen=True)
class FullRaceConfig:
    """Environment-wide inputs shared by every team and strategy."""

    race_name: str
    race_laps: int
    track_base_time: float
    pit_loss: float
    lap_1_fuel_time_loss: float
    compound_models: tuple[CompoundModel, ...]
    tire_sets: tuple[TireSet, ...]
    rules: RaceRules = field(default_factory=RaceRules)
    pace_mode_models: tuple[PaceModeModel, ...] = field(
        default_factory=normal_pace_mode_models
    )
    pit_reaction_time_seconds: float = 2.0
    race_control_events: tuple[RaceControlEvent, ...] = ()
    vsc_parameters: VSCParameters = field(default_factory=VSCParameters)
    safety_car_parameters: SafetyCarParameters = field(
        default_factory=SafetyCarParameters
    )
    race_control_mode: RaceControlMode = RaceControlMode.SCRIPTED
    race_control_seed: int = 0
    markov_race_control: MarkovRaceControlParameters = field(
        default_factory=MarkovRaceControlParameters
    )
    track_interactions: TrackInteractionParameters = field(
        default_factory=TrackInteractionParameters.disabled
    )

    background_traffic: BackgroundTrafficParameters = field(
        default_factory=BackgroundTrafficParameters
    )
    passing: PassingParameters = field(default_factory=PassingParameters)
    race_seed: int | None = None
    physics_uncertainty: PhysicsUncertaintyParameters = field(default_factory=PhysicsUncertaintyParameters)
    markov_forecast_laps: int | None = None

    def __post_init__(self) -> None:
        if not self.race_name.strip():
            raise ValueError("race_name must not be empty")
        if not isinstance(self.physics_uncertainty, PhysicsUncertaintyParameters):
            raise TypeError("physics_uncertainty must be PhysicsUncertaintyParameters")
        if self.markov_forecast_laps is not None and (
            isinstance(self.markov_forecast_laps, bool) or not isinstance(self.markov_forecast_laps, int)
            or self.markov_forecast_laps < 0
        ):
            raise ValueError("markov_forecast_laps must be a nonnegative integer or None")
        if self.race_laps < 1:
            raise ValueError("race_laps must be positive")
        if self.track_base_time <= 0:
            raise ValueError("track_base_time must be positive")
        if self.pit_loss < 0 or self.lap_1_fuel_time_loss < 0:
            raise ValueError("pit and fuel time losses must be non-negative")
        if (
            not math.isfinite(self.pit_reaction_time_seconds)
            or self.pit_reaction_time_seconds < 0
        ):
            raise ValueError("pit reaction time must be finite and non-negative")
        if not isinstance(self.vsc_parameters, VSCParameters):
            raise TypeError("vsc_parameters must be VSCParameters")
        if not isinstance(self.safety_car_parameters, SafetyCarParameters):
            raise TypeError("safety_car_parameters must be SafetyCarParameters")
        if not isinstance(self.race_control_mode, RaceControlMode):
            raise TypeError("race_control_mode must be RaceControlMode")
        if isinstance(self.race_control_seed, bool) or not isinstance(
            self.race_control_seed, int
        ):
            raise TypeError("race_control_seed must be an integer")
        if not isinstance(self.markov_race_control, MarkovRaceControlParameters):
            raise TypeError("markov_race_control must be MarkovRaceControlParameters")
        if not isinstance(self.background_traffic, BackgroundTrafficParameters):
            raise TypeError("background_traffic must be BackgroundTrafficParameters")
        if not isinstance(self.passing, PassingParameters):
            raise TypeError("passing must be PassingParameters")
        if not isinstance(self.track_interactions, TrackInteractionParameters):
            raise TypeError("track_interactions must be TrackInteractionParameters")

        if self.race_seed is not None:
            from full_race.seeding import derive_seed
            derive_seed(self.race_seed, "race_control")
            if any((self.race_control_seed, self.passing.seed, self.background_traffic.seed)):
                raise ValueError("race_seed cannot be combined with nondefault subsystem seeds")

        model_compounds = tuple(model.compound for model in self.compound_models)
        if len(model_compounds) != len(set(model_compounds)):
            raise ValueError("compound models must be unique")
        if set(model_compounds) != set(TireCompound):
            raise ValueError("Soft, Medium, and Hard compound models are required")

        inventory = TireInventory(self.tire_sets)
        available_sets = tuple(tire for tire in inventory.sets if tire.available)
        if not available_sets:
            raise ValueError("at least one available tire set is required")
        available_compounds = {tire.compound for tire in available_sets}
        if len(available_compounds) < self.rules.minimum_distinct_dry_compounds:
            raise ValueError("tire inventory cannot satisfy the compound requirement")

        mode_names = tuple(model.mode for model in self.pace_mode_models)
        if not mode_names:
            raise ValueError("at least one driver pace mode must be enabled")
        if len(mode_names) != len(set(mode_names)):
            raise ValueError("driver pace modes must be unique")
        if DriverPaceMode.NORMAL not in mode_names:
            raise ValueError("Normal driver pace mode must be enabled")

        events = tuple(self.race_control_events)
        if not all(isinstance(event, RaceControlEvent) for event in events):
            raise TypeError("race_control_events must contain RaceControlEvent")
        starts = tuple(event.start_lap for event in events)
        if starts != tuple(sorted(starts)):
            raise ValueError("race-control events must be in chronological order")
        previous_end = 0
        for event in events:
            if event.end_lap > self.race_laps:
                raise ValueError("race-control event extends beyond the race")
            if event.start_lap <= previous_end:
                raise ValueError("race-control events must not overlap")
            previous_end = event.end_lap
        if self.race_control_mode is RaceControlMode.MARKOV and events:
            raise ValueError("Markov race control cannot also use scripted events")

        object.__setattr__(self, "tire_sets", inventory.sets)
        object.__setattr__(self, "pace_mode_models", tuple(self.pace_mode_models))
        object.__setattr__(self, "race_control_events", events)

    def compound_model(self, compound: TireCompound) -> CompoundModel:
        return next(
            model for model in self.compound_models if model.compound == compound
        )

    def pace_mode_model(self, mode: DriverPaceMode) -> PaceModeModel:
        try:
            return next(
                model for model in self.pace_mode_models if model.mode == mode
            )
        except StopIteration as error:
            raise ValueError(f"driver pace mode is not enabled: {mode.value}") from error

    def race_control_status(self, lap: int) -> RaceControlStatus:
        """Return scripted public status; Markov status belongs to an environment."""
        if self.race_control_mode is RaceControlMode.MARKOV:
            raise RuntimeError("Markov status requires a RaceControlDirector")
        for event in self.race_control_events:
            if event.start_lap <= lap <= event.end_lap:
                next_state = RaceControlState.GREEN
                if lap < event.end_lap:
                    next_state = event.state
                else:
                    for candidate in self.race_control_events:
                        if candidate.start_lap == lap + 1:
                            next_state = candidate.state
                            break
                return RaceControlStatus(
                    state=event.state,
                    laps_elapsed=lap - event.start_lap,
                    ending_this_lap=next_state is not event.state,
                )
        previous_was_safety_car = any(
            event.state is RaceControlState.SAFETY_CAR and event.end_lap == lap - 1
            for event in self.race_control_events
        )
        return RaceControlStatus(is_restart=previous_was_safety_car)

    @property
    def available_inventory(self) -> TireInventory:
        return TireInventory(tuple(tire for tire in self.tire_sets if tire.available))


@dataclass(frozen=True)
class StrategyState:
    """All information needed to determine the optimal future from a lap."""

    lap: int
    current_tire: TireSet
    current_tire_age: int
    remaining_tires: TireInventory
    compounds_used: frozenset[TireCompound]
    stops_completed: int
    warmup_step: int
    effective_wear_units: int = 0

    def __post_init__(self) -> None:
        if self.lap < 1:
            raise ValueError("lap must be positive")
        if self.current_tire_age < 0:
            raise ValueError("current tire age must be non-negative")
        if self.remaining_tires.contains(self.current_tire.set_id):
            raise ValueError("the fitted tire cannot also remain in inventory")
        if self.current_tire.compound not in self.compounds_used:
            raise ValueError("the current compound must be marked as used")
        if (
            self.stops_completed < 0
            or self.warmup_step < 0
            or self.effective_wear_units < 0
        ):
            raise ValueError("stop, warm-up, and wear counters must be non-negative")
        if isinstance(self.effective_wear_units, bool) or not isinstance(
            self.effective_wear_units, int
        ):
            raise ValueError("effective wear units must be an integer")


@dataclass(frozen=True)
class SelectStartingTire:
    set_id: str


@dataclass(frozen=True)
class StayOut:
    mode: DriverPaceMode = DriverPaceMode.NORMAL


@dataclass(frozen=True)
class Pit:
    set_id: str
    mode: DriverPaceMode = DriverPaceMode.NORMAL


RaceAction = StayOut | Pit
STAY_OUT = StayOut()


def legal_starting_actions(config: FullRaceConfig) -> tuple[SelectStartingTire, ...]:
    """Return one starting action for each available physical tire set."""
    return tuple(
        SelectStartingTire(tire.set_id) for tire in config.available_inventory.sets
    )


def create_initial_state(
    config: FullRaceConfig, action: SelectStartingTire
) -> StrategyState:
    """Consume the selected set and create a lap-one planning state."""
    inventory = config.available_inventory
    try:
        starting_tire = inventory.get(action.set_id)
    except KeyError as error:
        raise ValueError("starting tire must be available") from error

    return StrategyState(
        lap=1,
        current_tire=starting_tire,
        current_tire_age=starting_tire.initial_age,
        remaining_tires=inventory.without(starting_tire.set_id),
        compounds_used=frozenset({starting_tire.compound}),
        stops_completed=0,
        # Starting tires are assumed to have been prepared before the race.
        warmup_step=len(config.compound_model(starting_tire.compound).warmup_profile),
        effective_wear_units=(
            starting_tire.initial_age * WEAR_UNITS_PER_NORMAL_LAP
        ),
    )


def legal_race_actions(
    config: FullRaceConfig, state: StrategyState
) -> tuple[RaceAction, ...]:
    """Generate allowed actions without filtering merely slow strategies."""
    if state.lap > config.race_laps:
        return ()

    actions: list[RaceAction] = [
        StayOut(model.mode) for model in config.pace_mode_models
    ]
    can_pit = (
        state.lap < config.race_laps
        and state.stops_completed < config.rules.maximum_stops
    )
    if not can_pit:
        return tuple(actions)

    for tire in state.remaining_tires.sets:
        if not tire.available:
            continue
        # The simplified dry-race model requires every ordinary stop to change
        # compound. Exceptional replacements for damage or race control belong
        # to the later environment model, not the pre-race action space.
        if not config.rules.allow_same_compound_stint and tire.compound == state.current_tire.compound:
            continue
        actions.extend(
            Pit(tire.set_id, model.mode) for model in config.pace_mode_models
        )
    return tuple(actions)
