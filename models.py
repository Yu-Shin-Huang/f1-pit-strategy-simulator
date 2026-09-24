"""Data models for the F1 pit strategy game."""

from dataclasses import dataclass, field, replace
from enum import Enum


class TireCompound(str, Enum):
    SOFT = "Soft"
    MEDIUM = "Medium"
    HARD = "Hard"


@dataclass(frozen=True)
class TireParameters:
    base_time: float
    alpha: float
    beta: float
    warmup_penalty: float


@dataclass(frozen=True)
class RaceParameters:
    soft: TireParameters = field(
        default_factory=lambda: TireParameters(90.0, 0.05, 0.002, 0.5)
    )
    medium: TireParameters = field(
        default_factory=lambda: TireParameters(90.4, 0.035, 0.001, 1.0)
    )
    hard: TireParameters = field(
        default_factory=lambda: TireParameters(90.8, 0.02, 0.0004, 1.5)
    )
    pit_loss: float = 22.0
    traffic_penalty: float = 3.0
    clean_air_bonus: float = 0.5
    available_pit_compounds: tuple[TireCompound, ...] = (
        TireCompound.MEDIUM,
        TireCompound.HARD,
    )

    def tire(self, compound: TireCompound) -> TireParameters:
        return {
            TireCompound.SOFT: self.soft,
            TireCompound.MEDIUM: self.medium,
            TireCompound.HARD: self.hard,
        }[compound]


@dataclass(frozen=True)
class RaceState:
    current_lap: int
    laps_remaining: int
    gap: float
    tire_age_a: int
    tire_age_b: int
    compound_a: TireCompound = TireCompound.SOFT
    compound_b: TireCompound = TireCompound.SOFT

    def __post_init__(self) -> None:
        if self.current_lap < 1:
            raise ValueError("current_lap must be positive")
        if self.laps_remaining < 1:
            raise ValueError("laps_remaining must be positive")
        if self.tire_age_a < 0 or self.tire_age_b < 0:
            raise ValueError("tire ages must be non-negative")

    def advance_one_lap(self, lap_time_a: float, lap_time_b: float) -> "RaceState":
        if self.laps_remaining <= 1:
            raise ValueError("cannot advance beyond the final lap")
        return replace(
            self,
            current_lap=self.current_lap + 1,
            laps_remaining=self.laps_remaining - 1,
            gap=self.gap + lap_time_b - lap_time_a,
            tire_age_a=self.tire_age_a + 1,
            tire_age_b=self.tire_age_b + 1,
        )


@dataclass(frozen=True)
class Action:
    compound: TireCompound | None = None

    @property
    def is_pit(self) -> bool:
        return self.compound is not None

    @property
    def label(self) -> str:
        return "Stay Out" if self.compound is None else f"Pit {self.compound.value}"


STAY_OUT = Action()


@dataclass(frozen=True)
class CellOutcome:
    payoff: float
    a_stop_offset: int | None = None
    a_compound: TireCompound | None = None
    b_stop_offset: int | None = None
    b_compound: TireCompound | None = None


@dataclass(frozen=True)
class PayoffMatrix:
    actions_a: tuple[Action, ...]
    actions_b: tuple[Action, ...]
    cells: dict[tuple[Action, Action], CellOutcome]

    def outcome(self, action_a: Action, action_b: Action) -> CellOutcome:
        return self.cells[(action_a, action_b)]


@dataclass(frozen=True)
class Decision:
    first_car_action: Action
    second_car_response: Action
    outcome: CellOutcome
