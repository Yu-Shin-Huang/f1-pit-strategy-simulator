"""Race-constant physics uncertainty; sampled truth stays out of team views."""
from dataclasses import dataclass
import math
import random
from full_race.seeding import derive_seed


@dataclass(frozen=True)
class PhysicsUncertaintyParameters:
    enabled: bool = False
    degradation_range: tuple[float, float] = (0.95, 1.05)
    warmup_range: tuple[float, float] = (0.90, 1.10)
    pace_offset_range: tuple[float, float] = (-0.10, 0.10)

    def __post_init__(self):
        if not isinstance(self.enabled, bool):
            raise TypeError("uncertainty enabled must be boolean")
        for name in ('degradation_range', 'warmup_range', 'pace_offset_range'):
            values = tuple(getattr(self, name))
            if len(values) != 2 or not all(math.isfinite(value) for value in values) or values[0] > values[1]:
                raise ValueError("physics ranges must contain finite ordered endpoints")
            if name != 'pace_offset_range' and values[0] <= 0:
                raise ValueError("physics multipliers must be positive")
            object.__setattr__(self, name, values)


@dataclass(frozen=True)
class PhysicsSample:
    car_id: str
    seed: int
    degradation_multiplier: float
    warmup_multiplier: float
    pace_offset: float

    def apply(self, nominal):
        from full_race.models import CarPerformanceParameters
        return CarPerformanceParameters(
            clean_air_pace_offset=nominal.clean_air_pace_offset + self.pace_offset,
            degradation_multiplier=nominal.degradation_multiplier * self.degradation_multiplier,
            warmup_multiplier=nominal.warmup_multiplier * self.warmup_multiplier)


def sample_physics(parameters, seed, car_id):
    """Named identity/factor streams survive entry reordering and added factors."""
    if not parameters.enabled:
        return None
    identity_seed = derive_seed(seed, car_id)
    def draw(name, bounds):
        return random.Random(derive_seed(identity_seed, name)).uniform(*bounds)
    return PhysicsSample(car_id, identity_seed,
                         draw('degradation', parameters.degradation_range),
                         draw('warmup', parameters.warmup_range),
                         draw('pace', parameters.pace_offset_range))
