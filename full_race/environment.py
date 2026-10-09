"""Authoritative lap-by-lap environment for one deterministic car."""

import math
from dataclasses import dataclass

from full_race.models import (
    FullRaceConfig,
    RaceAction,
    SelectStartingTire,
    StrategyState,
    TireSet,
    create_initial_state,
    legal_race_actions,
)
from full_race.physics import LapTimeBreakdown
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.transitions import transition
from models import TireCompound


@dataclass(frozen=True)
class CarPerformanceParameters:
    """Future car-specific modifiers; Phase 2.1 uses the neutral profile."""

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
class PublicRaceObservation:
    """Information about this car that may be visible to every team."""

    lap: int
    race_laps: int
    current_compound: TireCompound
    tire_stint_laps: int
    stops_completed: int
    finished: bool


@dataclass(frozen=True)
class TeamRaceObservation:
    """Public data plus private information belonging to the car's own team."""

    public: PublicRaceObservation
    elapsed_time: float
    current_tire_set_id: str
    physical_tire_age: int
    remaining_tire_sets: tuple[TireSet, ...]
    compounds_used: frozenset[TireCompound]
    legal_actions: tuple[RaceAction, ...]


@dataclass(frozen=True)
class EnvironmentLapRecord:
    """Authoritative record of one executed lap and its resulting state."""

    lap: int
    tire_set_id: str
    compound: TireCompound
    tire_age_at_start: int
    tire_stint_laps_at_start: int
    action: RaceAction
    time_breakdown: LapTimeBreakdown
    pit_loss: float
    total_time: float
    cumulative_time: float
    resulting_state: StrategyState


@dataclass(frozen=True)
class EnvironmentStepResult:
    """Completed lap plus the own-team observation for the next decision."""

    completed_lap: EnvironmentLapRecord
    observation: TeamRaceObservation
    finished: bool


@dataclass(frozen=True)
class EnvironmentResult:
    """Final authoritative result after the configured race distance."""

    total_time: float
    legal_finish: bool
    final_state: StrategyState
    lap_history: tuple[EnvironmentLapRecord, ...]


class FullRaceEnvironment:
    """Execute validated actions one lap at a time using shared Phase 1 physics."""

    def __init__(
        self,
        config: FullRaceConfig,
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        self.config = config
        self.car_performance = car_performance or CarPerformanceParameters()
        if not self.car_performance.is_neutral:
            raise ValueError(
                "custom car performance is reserved for Phase 2.4; "
                "Phase 2.1 requires the neutral profile"
            )
        self._state: StrategyState | None = None
        self._elapsed_time = 0.0
        self._history: list[EnvironmentLapRecord] = []
        self._finished = False
        self._legal_finish: bool | None = None

    @property
    def has_started(self) -> bool:
        return self._state is not None

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def elapsed_time(self) -> float:
        return self._elapsed_time

    @property
    def history(self) -> tuple[EnvironmentLapRecord, ...]:
        return tuple(self._history)

    def _require_state(self) -> StrategyState:
        if self._state is None:
            raise RuntimeError("race environment must be reset before use")
        return self._state

    def reset(self, starting_tire: SelectStartingTire) -> TeamRaceObservation:
        """Start a fresh race on one prepared physical tire set."""
        self._state = create_initial_state(self.config, starting_tire)
        self._elapsed_time = 0.0
        self._history = []
        self._finished = False
        self._legal_finish = None
        return self.observe()

    def public_observe(self) -> PublicRaceObservation:
        """Return only information intended to be public about this car."""
        state = self._require_state()
        return PublicRaceObservation(
            lap=state.lap,
            race_laps=self.config.race_laps,
            current_compound=state.current_tire.compound,
            tire_stint_laps=(
                state.current_tire_age - state.current_tire.initial_age
            ),
            stops_completed=state.stops_completed,
            finished=self._finished,
        )

    def legal_actions(self) -> tuple[RaceAction, ...]:
        state = self._require_state()
        return legal_race_actions(self.config, state)

    def observe(self) -> TeamRaceObservation:
        """Return filtered public data and this team's private information."""
        state = self._require_state()
        return TeamRaceObservation(
            public=self.public_observe(),
            elapsed_time=self._elapsed_time,
            current_tire_set_id=state.current_tire.set_id,
            physical_tire_age=state.current_tire_age,
            remaining_tire_sets=state.remaining_tires.sets,
            compounds_used=state.compounds_used,
            legal_actions=self.legal_actions(),
        )

    def step(self, action: RaceAction) -> EnvironmentStepResult:
        """Validate and execute exactly one complete racing lap."""
        state = self._require_state()
        if self._finished:
            raise RuntimeError("cannot step a finished race")
        if action not in self.legal_actions():
            raise ValueError(f"action is not legal on lap {state.lap}: {action!r}")

        outcome = transition(self.config, state, action)
        lap_total = outcome.immediate_time
        cumulative_time = self._elapsed_time + lap_total
        record = EnvironmentLapRecord(
            lap=state.lap,
            tire_set_id=state.current_tire.set_id,
            compound=state.current_tire.compound,
            tire_age_at_start=state.current_tire_age,
            tire_stint_laps_at_start=(
                state.current_tire_age - state.current_tire.initial_age
            ),
            action=action,
            time_breakdown=outcome.lap_time,
            pit_loss=outcome.pit_loss,
            total_time=lap_total,
            cumulative_time=cumulative_time,
            resulting_state=outcome.next_state,
        )

        self._state = outcome.next_state
        self._elapsed_time = cumulative_time
        self._history.append(record)
        if is_terminal(self.config, self._state):
            self._finished = True
            self._legal_finish = (
                terminal_future_cost(self.config, self._state) == 0.0
            )

        return EnvironmentStepResult(record, self.observe(), self._finished)

    def result(self) -> EnvironmentResult:
        """Return the final result only after the race has completed."""
        state = self._require_state()
        if not self._finished or self._legal_finish is None:
            raise RuntimeError("race result is unavailable before the finish")
        return EnvironmentResult(
            total_time=self._elapsed_time,
            legal_finish=self._legal_finish,
            final_state=state,
            lap_history=tuple(self._history),
        )
