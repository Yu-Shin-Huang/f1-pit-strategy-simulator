"""Data models for the F1 pit strategy game."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class RaceParameters:
    base_time: float = 90.0
    alpha: float = 0.05
    beta: float = 0.002
    pit_loss: float = 22.0
    traffic_penalty: float = 3.0
    clean_air_bonus: float = 0.5
    warmup_penalty: float = 1.5


@dataclass(frozen=True)
class RaceState:
    """State at the start of a lap in the final pit window.

    ``gap`` is B's time behind A in seconds (negative if B has moved ahead).
    ``laps_remaining`` includes the lap about to be run.
    """

    current_lap: int
    laps_remaining: int
    gap: float
    tire_age_a: int
    tire_age_b: int

    def __post_init__(self) -> None:
        if self.current_lap < 1:
            raise ValueError("current_lap must be positive")
        if self.laps_remaining < 1:
            raise ValueError("laps_remaining must be positive")
        if self.tire_age_a < 0 or self.tire_age_b < 0:
            raise ValueError("tire ages must be non-negative")

    def advance_one_lap(self, lap_time_a: float, lap_time_b: float) -> "RaceState":
        """Return the next-lap state after both cars stay out."""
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
class PayoffMatrix:
    mutual_pit: float
    overcut: float
    undercut: float
    both_stay: float


@dataclass(frozen=True)
class Decision:
    b_action: str
    a_response: str
    payoff: float
    a_counter_offset: int | None = None
