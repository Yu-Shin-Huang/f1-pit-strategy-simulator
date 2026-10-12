"""Immutable models for the deterministic full-race strategy planner.

This module implements roadmap steps 1.1 through 1.3 only: configuration,
planning state, and legal actions. Lap physics and state transitions belong to
later steps.
"""

import math
from dataclasses import dataclass, field

from models import TireCompound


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

    def __post_init__(self) -> None:
        if not self.race_name.strip():
            raise ValueError("race_name must not be empty")
        if self.race_laps < 1:
            raise ValueError("race_laps must be positive")
        if self.track_base_time <= 0:
            raise ValueError("track_base_time must be positive")
        if self.pit_loss < 0 or self.lap_1_fuel_time_loss < 0:
            raise ValueError("pit and fuel time losses must be non-negative")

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

        object.__setattr__(self, "tire_sets", inventory.sets)

    def compound_model(self, compound: TireCompound) -> CompoundModel:
        return next(
            model for model in self.compound_models if model.compound == compound
        )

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

    def __post_init__(self) -> None:
        if self.lap < 1:
            raise ValueError("lap must be positive")
        if self.current_tire_age < 0:
            raise ValueError("current tire age must be non-negative")
        if self.remaining_tires.contains(self.current_tire.set_id):
            raise ValueError("the fitted tire cannot also remain in inventory")
        if self.current_tire.compound not in self.compounds_used:
            raise ValueError("the current compound must be marked as used")
        if self.stops_completed < 0 or self.warmup_step < 0:
            raise ValueError("stop and warm-up counters must be non-negative")


@dataclass(frozen=True)
class SelectStartingTire:
    set_id: str


@dataclass(frozen=True)
class StayOut:
    pass


@dataclass(frozen=True)
class Pit:
    set_id: str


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
    )


def legal_race_actions(
    config: FullRaceConfig, state: StrategyState
) -> tuple[RaceAction, ...]:
    """Generate allowed actions without filtering merely slow strategies."""
    if state.lap > config.race_laps:
        return ()

    actions: list[RaceAction] = [STAY_OUT]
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
        if tire.compound == state.current_tire.compound:
            continue
        actions.append(Pit(tire.set_id))
    return tuple(actions)
