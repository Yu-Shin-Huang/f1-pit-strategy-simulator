"""Public conditional forecasts and private, reproducible traffic events."""

from dataclasses import dataclass
import random

from full_race.models import BackgroundTrafficParameters, RaceControlState


@dataclass(frozen=True)
class TrafficForecast:
    """Risk if stopping now; the following lap must also be GREEN."""

    probability: float = 0.0
    delay_seconds: float = 0.0

    @property
    def expected_delay(self) -> float:
        return self.probability * self.delay_seconds


@dataclass(frozen=True)
class TrafficEvent:
    """Private sampled result, available in authoritative logs only."""

    pit_lap: int
    forecast: TrafficForecast
    draw: float
    encountered: bool

    def delay_on(self, state: RaceControlState) -> float:
        return (
            self.forecast.delay_seconds
            if self.encountered and state is RaceControlState.GREEN else 0.0
        )


def traffic_forecast(
    parameters: BackgroundTrafficParameters,
    state: RaceControlState,
    lap: int,
    race_laps: int,
) -> TrafficForecast:
    if not parameters.enabled or state is not RaceControlState.GREEN or lap >= race_laps:
        return TrafficForecast()
    return TrafficForecast(parameters.probability, parameters.delay_seconds)


class BackgroundTrafficDirector:
    """Separate random stream: observing and invalid actions consume no draws."""

    def __init__(self, parameters: BackgroundTrafficParameters) -> None:
        self.parameters = parameters
        self.reset()

    def reset(self) -> None:
        self._rng = random.Random(self.parameters.seed)

    def sample(self, lap: int, forecast: TrafficForecast) -> TrafficEvent | None:
        if not self.parameters.enabled or forecast.delay_seconds == 0:
            return None
        draw = self._rng.random()
        return TrafficEvent(lap, forecast, draw, draw < forecast.probability)
