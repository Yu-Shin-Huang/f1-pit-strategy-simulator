"""Exogenous all-cause retirement risk, independent of strategy and race control."""
from dataclasses import dataclass
import math
import random
from full_race.seeding import derive_seed


@dataclass(frozen=True)
class RetirementRisk:
    race_probability: float = 0.0
    provenance: str = "Disabled"

    def __post_init__(self):
        if not math.isfinite(self.race_probability) or not 0 <= self.race_probability <= 1:
            raise ValueError("retirement probability must be in [0,1]")

    def per_lap(self, race_laps):
        # Applies to every racing lap, including VSC/SC, because the source is
        # all-cause retirements, not a green-lap crash exposure dataset.
        return 1 - (1 - self.race_probability) ** (1 / race_laps)


SOURCE = "2024 GP Racing Stats constructor retirements; 48 GP car starts; all causes, excludes DNS/DSQ; https://gpracingstats.com/seasons/2024-world-championship/constructor-stats/"
TEAM_RETIREMENT_RISKS = {
    "Red Bull": RetirementRisk(6 / 48, SOURCE),
    "Mercedes": RetirementRisk(4 / 48, SOURCE),
    "Ferrari": RetirementRisk(4 / 48, SOURCE),
}


@dataclass(frozen=True)
class RetirementDraw:
    car_id: str
    lap: int
    probability: float
    draw: float
    retired: bool


class RetirementDirector:
    def __init__(self, seed):
        self.seed = seed
        self.reset()

    def reset(self):
        self._streams = {}

    def sample(self, car_id, lap, probability):
        if probability == 0:
            return None
        # Identity streams preserve another car's draws after a retirement.
        if car_id not in self._streams:
            self._streams[car_id] = random.Random(derive_seed(self.seed, car_id))
        rng = self._streams[car_id]
        draw = rng.random()
        return RetirementDraw(car_id, lap, probability, draw, draw < probability)
