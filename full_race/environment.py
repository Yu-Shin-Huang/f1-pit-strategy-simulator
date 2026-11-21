"""Authoritative lap-by-lap environment for one deterministic car."""

from dataclasses import dataclass, replace
from full_race.seeding import RaceSeedMetadata, seed_metadata
from full_race.uncertainty import PhysicsSample, sample_physics

from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    RaceAction,
    Pit,
    RaceControlState,
    RaceControlStatus,
    SelectStartingTire,
    StrategyState,
    TireSet,
    create_initial_state,
    legal_race_actions,
)
from full_race.physics import LapTimeBreakdown
from full_race.interactions import FollowingEffect
from full_race.race_control import RaceControlDirector
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.transitions import transition
from full_race.background_traffic import (
    BackgroundTrafficDirector, TrafficEvent, TrafficForecast, traffic_forecast,
)
from models import TireCompound


@dataclass(frozen=True)
class PublicRaceObservation:
    """Information about this car that may be visible to every team."""

    lap: int
    race_laps: int
    current_compound: TireCompound
    tire_stint_laps: int
    stops_completed: int
    finished: bool
    race_control: RaceControlStatus
    pit_traffic_forecast: TrafficForecast = TrafficForecast()


@dataclass(frozen=True)
class TeamRaceObservation:
    """Public data plus private information belonging to the car's own team."""

    public: PublicRaceObservation
    elapsed_time: float
    current_tire_set_id: str
    physical_tire_age: int
    effective_wear_units: int
    remaining_tire_sets: tuple[TireSet, ...]
    compounds_used: frozenset[TireCompound]
    legal_actions: tuple[RaceAction, ...]
    pending_traffic_forecast: TrafficForecast = TrafficForecast()
    last_background_traffic_loss: float = 0.0


@dataclass(frozen=True)
class EnvironmentLapRecord:
    """Authoritative record of one executed lap and its resulting state."""

    lap: int
    tire_set_id: str
    compound: TireCompound
    tire_age_at_start: int
    tire_stint_laps_at_start: int
    effective_wear_units_at_start: int
    action: RaceAction
    race_control_state: RaceControlState
    time_breakdown: LapTimeBreakdown
    pit_loss: float
    wear_increment_units: int
    total_time: float
    cumulative_time: float
    resulting_state: StrategyState
    gap_compression_gain: float = 0.0
    # Starting-snapshot estimate; an applied pass logs actual pre/post exposure
    # in MultiCarLapResult.passing_outcomes[*].successful_timing.
    following_effect: FollowingEffect = FollowingEffect()
    sampled_traffic: TrafficEvent | None = None
    resolved_traffic: TrafficEvent | None = None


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
    seeds: RaceSeedMetadata | None = None
    retired: bool = False
    retirement_lap: int | None = None
    physics_sample: PhysicsSample | None = None


class FullRaceEnvironment:
    """Execute validated actions one lap at a time using shared Phase 1 physics."""

    def __init__(
        self,
        config: FullRaceConfig,
        car_performance: CarPerformanceParameters | None = None,
    ) -> None:
        self.config = config
        self.car_performance = car_performance or CarPerformanceParameters()
        self._physics_sample = None
        self._actual_performance = self.car_performance
        self._state: StrategyState | None = None
        self._elapsed_time = 0.0
        self._history: list[EnvironmentLapRecord] = []
        self._finished = False
        self._legal_finish: bool | None = None
        self._race_control = RaceControlDirector(config)
        self._traffic = BackgroundTrafficDirector(replace(
            config.background_traffic, seed=seed_metadata(config).background_traffic))
        self._pending_traffic: TrafficEvent | None = None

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
        self._physics_sample = sample_physics(self.config.physics_uncertainty,
                                             seed_metadata(self.config).physics, 'single-car')
        self._actual_performance = (self._physics_sample.apply(self.car_performance)
                                    if self._physics_sample else self.car_performance)
        self._elapsed_time = 0.0
        self._history = []
        self._finished = False
        self._legal_finish = None
        self._race_control.reset()
        self._traffic.reset()
        self._pending_traffic = None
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
            race_control=self._race_control.status,
            pit_traffic_forecast=traffic_forecast(
                self.config.background_traffic, self._race_control.status.state,
                state.lap, self.config.race_laps,
            ),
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
            effective_wear_units=state.effective_wear_units,
            remaining_tire_sets=state.remaining_tires.sets,
            compounds_used=state.compounds_used,
            legal_actions=self.legal_actions(),
            last_background_traffic_loss=(
                self._history[-1].time_breakdown.background_traffic_loss if self._history else 0.0
            ),
            pending_traffic_forecast=(
                self._pending_traffic.forecast if self._pending_traffic else TrafficForecast()
            ),
        )

    def step(self, action: RaceAction) -> EnvironmentStepResult:
        """Validate and execute exactly one complete racing lap."""
        state = self._require_state()
        if self._finished:
            raise RuntimeError("cannot step a finished race")
        if action not in self.legal_actions():
            raise ValueError(f"action is not legal on lap {state.lap}: {action!r}")

        outcome = transition(
            self.config,
            state,
            action,
            self._actual_performance,
            self._race_control.status,
        )
        pending = self._pending_traffic
        loss = pending.delay_on(self._race_control.status.state) if pending else 0.0
        outcome = replace(outcome, lap_time=replace(
            outcome.lap_time, background_traffic_loss=loss,
        ))
        forecast = self.public_observe().pit_traffic_forecast
        sampled = self._traffic.sample(state.lap, forecast) if isinstance(action, Pit) else None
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
            effective_wear_units_at_start=state.effective_wear_units,
            action=action,
            race_control_state=self._race_control.status.state,
            time_breakdown=outcome.lap_time,
            pit_loss=outcome.pit_loss,
            wear_increment_units=outcome.wear_increment_units,
            total_time=lap_total,
            cumulative_time=cumulative_time,
            resulting_state=outcome.next_state,
            sampled_traffic=sampled,
            resolved_traffic=pending,
        )

        self._pending_traffic = sampled
        self._state = outcome.next_state
        self._elapsed_time = cumulative_time
        self._history.append(record)
        self._race_control.advance_after_lap()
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
            seeds=seed_metadata(self.config),
            physics_sample=self._physics_sample,
        )
