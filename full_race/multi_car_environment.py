"""Synchronized three-car environment built on the shared lap transition."""

import math
from dataclasses import dataclass

from full_race.environment import (
    EnvironmentLapRecord,
    EnvironmentResult,
    PublicRaceObservation,
    TeamRaceObservation,
)
from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    RaceAction,
    SelectStartingTire,
    StrategyState,
    create_initial_state,
    legal_race_actions,
)
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.transitions import transition
from models import TireCompound


@dataclass(frozen=True)
class CarEntry:
    """Static identity and clean-air characteristics of one race entrant."""

    car_id: str
    display_name: str
    performance: CarPerformanceParameters = CarPerformanceParameters()
    initial_time_offset: float = 0.0

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("car_id must not be empty")
        if not self.display_name.strip():
            raise ValueError("display_name must not be empty")
        if not math.isfinite(self.initial_time_offset) or self.initial_time_offset < 0:
            raise ValueError("initial_time_offset must be finite and non-negative")


@dataclass(frozen=True)
class CarRuntimeState:
    """Authoritative independent state and timing history for one car."""

    car_id: str
    strategy_state: StrategyState
    elapsed_time: float
    lap_history: tuple[EnvironmentLapRecord, ...] = ()


@dataclass(frozen=True)
class MultiCarRaceState:
    """One shared race lap plus every car's independent runtime state."""

    lap: int
    cars: tuple[CarRuntimeState, ...]
    finished: bool


@dataclass(frozen=True)
class SharedRaceObservation:
    """Environment-wide information seen by every team."""

    lap: int
    race_laps: int
    finished: bool


@dataclass(frozen=True)
class PublicCarObservation:
    """Opponent information visible without exposing private tire state."""

    car_id: str
    display_name: str
    current_compound: TireCompound
    tire_stint_laps: int
    stops_completed: int
    finished: bool


@dataclass(frozen=True)
class CarTeamRaceObservation:
    """One team's private view plus public summaries of the other cars."""

    car_id: str
    shared: SharedRaceObservation
    own: TeamRaceObservation
    competitors: tuple[PublicCarObservation, ...]


@dataclass(frozen=True)
class MultiCarRaceObservation:
    """All team-specific views emitted after one synchronized update."""

    shared: SharedRaceObservation
    team_views: tuple[CarTeamRaceObservation, ...]

    def for_car(self, car_id: str) -> CarTeamRaceObservation:
        for view in self.team_views:
            if view.car_id == car_id:
                return view
        raise KeyError(f"unknown car: {car_id}")


@dataclass(frozen=True)
class CarLapResult:
    """One car's authoritative result for a synchronized racing lap."""

    car_id: str
    record: EnvironmentLapRecord


@dataclass(frozen=True)
class MultiCarLapResult:
    """Results for all cars after exactly one shared lap."""

    completed_lap: int
    car_results: tuple[CarLapResult, ...]
    observation: MultiCarRaceObservation
    finished: bool

    def for_car(self, car_id: str) -> CarLapResult:
        for result in self.car_results:
            if result.car_id == car_id:
                return result
        raise KeyError(f"unknown car: {car_id}")


@dataclass(frozen=True)
class MultiCarRaceResult:
    """Independent legal finishing results for all synchronized cars."""

    cars: tuple[tuple[str, EnvironmentResult], ...]
    shared_lap_history: tuple[MultiCarLapResult, ...]

    def for_car(self, car_id: str) -> EnvironmentResult:
        for result_car_id, result in self.cars:
            if result_car_id == car_id:
                return result
        raise KeyError(f"unknown car: {car_id}")


class MultiCarRaceEnvironment:
    """Advance exactly three independent cars through one shared race clock."""

    REQUIRED_CAR_COUNT = 3

    def __init__(
        self,
        config: FullRaceConfig,
        entries: tuple[CarEntry, ...],
    ) -> None:
        if len(entries) != self.REQUIRED_CAR_COUNT:
            raise ValueError("Phase 3.1 requires exactly three car entries")
        identifiers = tuple(entry.car_id for entry in entries)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("car IDs must be unique")
        self.config = config
        self.entries = tuple(entries)
        self._entry_by_id = {entry.car_id: entry for entry in entries}
        self._runtimes: dict[str, CarRuntimeState] = {}
        self._lap = 1
        self._finished = False
        self._history: list[MultiCarLapResult] = []

    @property
    def has_started(self) -> bool:
        return bool(self._runtimes)

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def history(self) -> tuple[MultiCarLapResult, ...]:
        return tuple(self._history)

    @property
    def state(self) -> MultiCarRaceState:
        self._require_started()
        return MultiCarRaceState(
            lap=self._lap,
            cars=tuple(self._runtimes[entry.car_id] for entry in self.entries),
            finished=self._finished,
        )

    def _require_started(self) -> None:
        if not self._runtimes:
            raise RuntimeError("multi-car environment must be reset before use")

    def _validate_car_keys(self, values: dict[str, object], label: str) -> None:
        expected = set(self._entry_by_id)
        received = set(values)
        missing = sorted(expected - received)
        unknown = sorted(received - expected)
        if missing or unknown:
            raise ValueError(
                f"{label} must contain exactly one value per car; "
                f"missing={missing}, unknown={unknown}"
            )

    def reset(
        self,
        starting_tires: dict[str, SelectStartingTire],
    ) -> MultiCarRaceObservation:
        """Atomically create three prepared lap-one strategy states."""
        self._validate_car_keys(starting_tires, "starting tires")
        proposed: dict[str, CarRuntimeState] = {}
        for entry in self.entries:
            state = create_initial_state(self.config, starting_tires[entry.car_id])
            proposed[entry.car_id] = CarRuntimeState(
                car_id=entry.car_id,
                strategy_state=state,
                elapsed_time=entry.initial_time_offset,
            )

        self._runtimes = proposed
        self._lap = 1
        self._finished = False
        self._history = []
        return self.observe()

    def _public_car_observation(self, car_id: str) -> PublicCarObservation:
        runtime = self._runtimes[car_id]
        state = runtime.strategy_state
        entry = self._entry_by_id[car_id]
        return PublicCarObservation(
            car_id=car_id,
            display_name=entry.display_name,
            current_compound=state.current_tire.compound,
            tire_stint_laps=state.current_tire_age - state.current_tire.initial_age,
            stops_completed=state.stops_completed,
            finished=is_terminal(self.config, state),
        )

    def _team_observation(self, car_id: str) -> CarTeamRaceObservation:
        runtime = self._runtimes[car_id]
        state = runtime.strategy_state
        shared = SharedRaceObservation(self._lap, self.config.race_laps, self._finished)
        own_public = PublicRaceObservation(
            lap=state.lap,
            race_laps=self.config.race_laps,
            current_compound=state.current_tire.compound,
            tire_stint_laps=state.current_tire_age - state.current_tire.initial_age,
            stops_completed=state.stops_completed,
            finished=is_terminal(self.config, state),
        )
        own = TeamRaceObservation(
            public=own_public,
            elapsed_time=runtime.elapsed_time,
            current_tire_set_id=state.current_tire.set_id,
            physical_tire_age=state.current_tire_age,
            effective_wear_units=state.effective_wear_units,
            remaining_tire_sets=state.remaining_tires.sets,
            compounds_used=state.compounds_used,
            legal_actions=legal_race_actions(self.config, state),
        )
        competitors = tuple(
            self._public_car_observation(entry.car_id)
            for entry in self.entries
            if entry.car_id != car_id
        )
        return CarTeamRaceObservation(car_id, shared, own, competitors)

    def observe(self) -> MultiCarRaceObservation:
        """Return one privacy-filtered team view for every configured car."""
        self._require_started()
        shared = SharedRaceObservation(self._lap, self.config.race_laps, self._finished)
        return MultiCarRaceObservation(
            shared=shared,
            team_views=tuple(
                self._team_observation(entry.car_id) for entry in self.entries
            ),
        )

    def legal_actions(self, car_id: str) -> tuple[RaceAction, ...]:
        self._require_started()
        try:
            state = self._runtimes[car_id].strategy_state
        except KeyError as error:
            raise KeyError(f"unknown car: {car_id}") from error
        return legal_race_actions(self.config, state)

    def step(self, actions: dict[str, RaceAction]) -> MultiCarLapResult:
        """Validate all actions first, then commit one lap for every car."""
        self._require_started()
        if self._finished:
            raise RuntimeError("cannot step a finished multi-car race")
        self._validate_car_keys(actions, "joint actions")

        for entry in self.entries:
            runtime = self._runtimes[entry.car_id]
            state = runtime.strategy_state
            if state.lap != self._lap:
                raise RuntimeError("car state is not synchronized with shared lap")
            if actions[entry.car_id] not in legal_race_actions(self.config, state):
                raise ValueError(
                    f"action is not legal for {entry.car_id} on lap "
                    f"{self._lap}: {actions[entry.car_id]!r}"
                )

        outcomes = {
            entry.car_id: transition(
                self.config,
                self._runtimes[entry.car_id].strategy_state,
                actions[entry.car_id],
                entry.performance,
            )
            for entry in self.entries
        }
        new_runtimes: dict[str, CarRuntimeState] = {}
        car_results: list[CarLapResult] = []
        for entry in self.entries:
            old = self._runtimes[entry.car_id]
            old_state = old.strategy_state
            outcome = outcomes[entry.car_id]
            cumulative_time = old.elapsed_time + outcome.immediate_time
            record = EnvironmentLapRecord(
                lap=self._lap,
                tire_set_id=old_state.current_tire.set_id,
                compound=old_state.current_tire.compound,
                tire_age_at_start=old_state.current_tire_age,
                tire_stint_laps_at_start=(
                    old_state.current_tire_age - old_state.current_tire.initial_age
                ),
                effective_wear_units_at_start=old_state.effective_wear_units,
                action=actions[entry.car_id],
                time_breakdown=outcome.lap_time,
                pit_loss=outcome.pit_loss,
                wear_increment_units=outcome.wear_increment_units,
                total_time=outcome.immediate_time,
                cumulative_time=cumulative_time,
                resulting_state=outcome.next_state,
            )
            new_runtimes[entry.car_id] = CarRuntimeState(
                car_id=entry.car_id,
                strategy_state=outcome.next_state,
                elapsed_time=cumulative_time,
                lap_history=old.lap_history + (record,),
            )
            car_results.append(CarLapResult(entry.car_id, record))

        completed_lap = self._lap
        self._runtimes = new_runtimes
        self._lap += 1
        self._finished = all(
            is_terminal(self.config, runtime.strategy_state)
            for runtime in self._runtimes.values()
        )
        result = MultiCarLapResult(
            completed_lap=completed_lap,
            car_results=tuple(car_results),
            observation=self.observe(),
            finished=self._finished,
        )
        self._history.append(result)
        return result

    def result(self) -> MultiCarRaceResult:
        """Return independent car results after all cars finish the shared race."""
        self._require_started()
        if not self._finished:
            raise RuntimeError("multi-car race result is unavailable before the finish")
        car_results = []
        for entry in self.entries:
            runtime = self._runtimes[entry.car_id]
            state = runtime.strategy_state
            car_results.append(
                (
                    entry.car_id,
                    EnvironmentResult(
                        total_time=runtime.elapsed_time,
                        legal_finish=terminal_future_cost(self.config, state) == 0.0,
                        final_state=state,
                        lap_history=runtime.lap_history,
                    ),
                )
            )
        return MultiCarRaceResult(tuple(car_results), tuple(self._history))
