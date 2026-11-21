"""Synchronized three-car environment built on the shared lap transition."""

import math
from dataclasses import dataclass, replace
from full_race.seeding import RaceSeedMetadata, seed_metadata
from functools import cmp_to_key

from full_race.environment import (
    EnvironmentLapRecord,
    EnvironmentResult,
    PublicRaceObservation,
    TeamRaceObservation,
)
from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    Pit,
    PassingMode,
    RaceControlState,
    RaceControlStatus,
    RaceAction,
    SelectStartingTire,
    StrategyState,
    create_initial_state,
    legal_race_actions,
)
from full_race.terminal import is_terminal, terminal_future_cost
from full_race.race_control import RaceControlDirector
from full_race.transitions import transition
from full_race.passing import FieldCarTiming, PassBranch, PassingDirector, PassingOutcome, assess_pass
from full_race.successful_pass import resolve_successful_pass
from full_race.failed_pass import resolve_failed_pass
from full_race.field_interactions import resolve_field_interactions
from full_race.field_timing import compressed_safety_car_times
from full_race.background_traffic import (
    BackgroundTrafficDirector, TrafficEvent, TrafficForecast, traffic_forecast,
)
from models import TireCompound
from full_race.retirement import RetirementRisk, RetirementDirector, RetirementDraw
from full_race.uncertainty import PhysicsSample, sample_physics


@dataclass(frozen=True)
class CarEntry:
    """Static identity and clean-air characteristics of one race entrant."""

    car_id: str
    display_name: str
    performance: CarPerformanceParameters = CarPerformanceParameters()
    initial_time_offset: float = 0.0
    retirement_risk: RetirementRisk = RetirementRisk()

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("car_id must not be empty")
        if not isinstance(self.retirement_risk, RetirementRisk):
            raise TypeError("retirement_risk must be RetirementRisk")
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
    retirement_lap: int | None = None


@dataclass(frozen=True)
class MultiCarRaceState:
    """One shared race lap plus every car's independent runtime state."""

    lap: int
    cars: tuple[CarRuntimeState, ...]
    finished: bool
    classification: "FieldClassification"


@dataclass(frozen=True)
class ClassifiedCar:
    """One car's position and timing gaps at a lap boundary."""

    position: int
    car_id: str
    display_name: str
    completed_laps: int
    cumulative_elapsed_time: float
    gap_to_leader: float
    gap_to_car_ahead: float | None
    gap_to_car_behind: float | None
    position_change: int
    retired: bool = False


@dataclass(frozen=True)
class FieldClassification:
    """Complete deterministic order at one synchronized lap boundary."""

    completed_lap: int
    ordered_cars: tuple[ClassifiedCar, ...]

    def for_car(self, car_id: str) -> ClassifiedCar:
        for car in self.ordered_cars:
            if car.car_id == car_id:
                return car
        raise KeyError(f"unknown car: {car_id}")


@dataclass(frozen=True)
class SharedRaceObservation:
    """Environment-wide information seen by every team."""

    lap: int
    race_laps: int
    finished: bool
    classification: FieldClassification
    race_control: RaceControlStatus
    pit_traffic_forecast: TrafficForecast = TrafficForecast()


@dataclass(frozen=True)
class PublicCarObservation:
    """Opponent information visible without exposing private tire state."""

    car_id: str
    display_name: str
    current_compound: TireCompound
    tire_stint_laps: int
    stops_completed: int
    finished: bool
    position: int
    gap_to_leader: float
    gap_to_car_ahead: float | None
    gap_to_car_behind: float | None
    last_lap_time: float | None
    last_lap_was_pit: bool
    pending_traffic_forecast: TrafficForecast = TrafficForecast()
    retired: bool = False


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
    starting_classification: FieldClassification
    car_results: tuple[CarLapResult, ...]
    ending_classification: FieldClassification
    observation: MultiCarRaceObservation
    finished: bool
    passing_outcomes: tuple[PassingOutcome, ...] = ()
    interaction_timings: tuple[FieldCarTiming, ...] = ()
    retirement_draws: tuple[RetirementDraw, ...] = ()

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
    final_classification: FieldClassification
    seeds: RaceSeedMetadata | None = None
    retirement_draws: tuple[RetirementDraw, ...] = ()
    physics_samples: tuple[PhysicsSample, ...] = ()

    def for_car(self, car_id: str) -> EnvironmentResult:
        for result_car_id, result in self.cars:
            if result_car_id == car_id:
                return result
        raise KeyError(f"unknown car: {car_id}")


class MultiCarRaceEnvironment:
    """Advance exactly three independent cars through one shared race clock."""

    REQUIRED_CAR_COUNT = 3
    TIMING_TIE_TOLERANCE = 1e-9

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
        self._classification: FieldClassification | None = None
        self._race_control = RaceControlDirector(config)
        self._traffic = BackgroundTrafficDirector(replace(
            config.background_traffic, seed=seed_metadata(config).background_traffic))
        self._passing = PassingDirector(replace(
            config.passing, seed=seed_metadata(config).passing))
        self._pending_traffic: dict[str, TrafficEvent] = {}
        self._retirement = RetirementDirector(seed_metadata(config).retirement)
        self._retirement_draws = []
        self._physics_samples = {}
        self._actual_performances = {}

    @property
    def active_car_ids(self):
        return tuple(entry.car_id for entry in self.entries
                     if self._runtimes[entry.car_id].retirement_lap is None)

    @property
    def retirement_draws(self):
        return tuple(self._retirement_draws)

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
            classification=self._require_classification(),
        )

    def _require_started(self) -> None:
        if not self._runtimes:
            raise RuntimeError("multi-car environment must be reset before use")

    def _require_classification(self) -> FieldClassification:
        if self._classification is None:
            raise RuntimeError("race classification is unavailable before reset")
        return self._classification

    def _calculate_classification(
        self,
        previous_order: tuple[str, ...],
        initial: bool = False,
        position_reference_order: tuple[str, ...] | None = None,
    ) -> FieldClassification:
        """Sort distance then time, preserving previous order for timing ties."""
        previous_position = {
            car_id: index for index, car_id in enumerate(previous_order, start=1)
        }
        reference_position = {
            car_id: index for index, car_id in enumerate(
                position_reference_order or previous_order,
                start=1,
            )
        }

        def compare(first_id: str, second_id: str) -> int:
            first = self._runtimes[first_id]
            second = self._runtimes[second_id]
            if (first.retirement_lap is None) != (second.retirement_lap is None):
                return -1 if first.retirement_lap is None else 1
            first_laps = first.strategy_state.lap - 1
            second_laps = second.strategy_state.lap - 1
            if first_laps != second_laps:
                return -1 if first_laps > second_laps else 1
            difference = first.elapsed_time - second.elapsed_time
            if abs(difference) > self.TIMING_TIE_TOLERANCE:
                return -1 if difference < 0 else 1
            first_previous = previous_position.get(first_id, len(previous_order) + 1)
            second_previous = previous_position.get(second_id, len(previous_order) + 1)
            if first_previous != second_previous:
                return -1 if first_previous < second_previous else 1
            return -1 if first_id < second_id else (1 if first_id > second_id else 0)

        ordered_ids = tuple(
            sorted(self._runtimes, key=cmp_to_key(compare))
        )
        leader = self._runtimes[ordered_ids[0]]
        cars: list[ClassifiedCar] = []
        for index, car_id in enumerate(ordered_ids):
            runtime = self._runtimes[car_id]
            ahead = self._runtimes[ordered_ids[index - 1]] if index else None
            behind = (
                self._runtimes[ordered_ids[index + 1]]
                if index + 1 < len(ordered_ids)
                else None
            )
            position = index + 1
            cars.append(
                ClassifiedCar(
                    position=position,
                    car_id=car_id,
                    display_name=self._entry_by_id[car_id].display_name,
                    completed_laps=runtime.strategy_state.lap - 1,
                    cumulative_elapsed_time=runtime.elapsed_time,
                    gap_to_leader=(math.inf if runtime.retirement_lap is not None else
                                   max(0.0, runtime.elapsed_time - leader.elapsed_time)),
                    gap_to_car_ahead=(
                        None
                        if ahead is None or runtime.retirement_lap is not None
                        else max(0.0, runtime.elapsed_time - ahead.elapsed_time)
                    ),
                    gap_to_car_behind=(
                        None
                        if behind is None or behind.retirement_lap is not None or runtime.retirement_lap is not None
                        else max(0.0, behind.elapsed_time - runtime.elapsed_time)
                    ),
                    position_change=(
                        0
                        if initial
                        else reference_position.get(car_id, position) - position
                    ),
                    retired=runtime.retirement_lap is not None,
                )
            )
        return FieldClassification(
            completed_lap=max(
                runtime.strategy_state.lap - 1
                for runtime in self._runtimes.values()
            ),
            ordered_cars=tuple(cars),
        )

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
        self._physics_samples = {entry.car_id: sample_physics(
            self.config.physics_uncertainty, seed_metadata(self.config).physics, entry.car_id)
            for entry in self.entries}
        self._actual_performances = {entry.car_id:
            self._physics_samples[entry.car_id].apply(entry.performance)
            if self._physics_samples[entry.car_id] else entry.performance
            for entry in self.entries}
        self._lap = 1
        self._finished = False
        self._history = []
        self._race_control.reset()
        self._traffic.reset()
        self._passing.reset()
        self._retirement.reset()
        self._retirement_draws = []
        self._pending_traffic = {}
        self._classification = self._calculate_classification(
            tuple(entry.car_id for entry in self.entries),
            initial=True,
        )
        return self.observe()

    def _public_car_observation(self, car_id: str) -> PublicCarObservation:
        runtime = self._runtimes[car_id]
        state = runtime.strategy_state
        entry = self._entry_by_id[car_id]
        classified = self._require_classification().for_car(car_id)
        last_lap = runtime.lap_history[-1] if runtime.lap_history else None
        return PublicCarObservation(
            car_id=car_id,
            display_name=entry.display_name,
            current_compound=state.current_tire.compound,
            tire_stint_laps=state.current_tire_age - state.current_tire.initial_age,
            stops_completed=state.stops_completed,
            finished=is_terminal(self.config, state) or runtime.retirement_lap is not None,
            position=classified.position,
            gap_to_leader=classified.gap_to_leader,
            gap_to_car_ahead=classified.gap_to_car_ahead,
            gap_to_car_behind=classified.gap_to_car_behind,
            last_lap_time=None if last_lap is None else last_lap.total_time,
            pending_traffic_forecast=(
                self._pending_traffic[car_id].forecast
                if car_id in self._pending_traffic else TrafficForecast()
            ),
            last_lap_was_pit=(
                last_lap is not None and isinstance(last_lap.action, Pit)
            ),
            retired=runtime.retirement_lap is not None,
        )

    def _team_observation(self, car_id: str) -> CarTeamRaceObservation:
        runtime = self._runtimes[car_id]
        state = runtime.strategy_state
        shared = SharedRaceObservation(
            self._lap,
            self.config.race_laps,
            self._finished,
            self._require_classification(),
            self._race_control.status,
            traffic_forecast(self.config.background_traffic, self._race_control.status.state,
                             self._lap, self.config.race_laps),
        )
        own_public = PublicRaceObservation(
            lap=state.lap,
            race_laps=self.config.race_laps,
            current_compound=state.current_tire.compound,
            tire_stint_laps=state.current_tire_age - state.current_tire.initial_age,
            stops_completed=state.stops_completed,
            finished=is_terminal(self.config, state) or runtime.retirement_lap is not None,
            race_control=self._race_control.status,
            pit_traffic_forecast=shared.pit_traffic_forecast,
        )
        own = TeamRaceObservation(
            public=own_public,
            elapsed_time=runtime.elapsed_time,
            current_tire_set_id=state.current_tire.set_id,
            physical_tire_age=state.current_tire_age,
            effective_wear_units=state.effective_wear_units,
            remaining_tire_sets=state.remaining_tires.sets,
            compounds_used=state.compounds_used,
            legal_actions=self.legal_actions(car_id),
            last_background_traffic_loss=(
                runtime.lap_history[-1].time_breakdown.background_traffic_loss
                if runtime.lap_history else 0.0
            ),
            pending_traffic_forecast=(
                self._pending_traffic[car_id].forecast
                if car_id in self._pending_traffic else TrafficForecast()
            ),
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
        shared = SharedRaceObservation(
            self._lap,
            self.config.race_laps,
            self._finished,
            self._require_classification(),
            self._race_control.status,
            traffic_forecast(self.config.background_traffic, self._race_control.status.state,
                             self._lap, self.config.race_laps),
        )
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
        return (() if self._runtimes[car_id].retirement_lap is not None
                else legal_race_actions(self.config, state))

    def _compress_safety_car_field(
        self,
        previous_order: tuple[str, ...],
        ending_this_lap: bool,
    ) -> tuple[str, ...]:
        """Compress provisional post-pit gaps without changing that order."""
        provisional = self._calculate_classification(previous_order)
        ordered = tuple(car for car in provisional.ordered_cars if not car.retired)
        compressed = compressed_safety_car_times(
            self.config, {car.car_id: car.cumulative_elapsed_time for car in ordered},
            tuple(car.car_id for car in ordered), ending_this_lap,
        )
        adjusted = {car: runtime for car, runtime in self._runtimes.items()
                    if runtime.retirement_lap is not None}
        for car in ordered:
            runtime = self._runtimes[car.car_id]
            new_elapsed = compressed[car.car_id]
            compression_gain = runtime.elapsed_time - new_elapsed
            old_record = runtime.lap_history[-1]
            new_record = replace(
                old_record,
                gap_compression_gain=compression_gain,
                total_time=old_record.total_time - compression_gain,
                cumulative_time=new_elapsed,
            )
            adjusted[car.car_id] = replace(
                runtime,
                elapsed_time=new_elapsed,
                lap_history=runtime.lap_history[:-1] + (new_record,),
            )
        self._runtimes = adjusted
        return tuple(car.car_id for car in ordered)

    def step(self, actions: dict[str, RaceAction]) -> MultiCarLapResult:
        """Validate all actions first, then commit one lap for every car."""
        self._require_started()
        if self._finished:
            raise RuntimeError("cannot step a finished multi-car race")
        active_entries = tuple(entry for entry in self.entries if entry.car_id in self.active_car_ids)
        if set(actions) != set(self.active_car_ids):
            raise ValueError(f"joint actions must contain exactly the active cars; "
                             f"missing={sorted(set(self.active_car_ids) - set(actions))}, "
                             f"unknown={sorted(set(actions) - set(self.active_car_ids))}")
        full_starting_classification = self._require_classification()
        starting_classification = replace(full_starting_classification, ordered_cars=tuple(
            car for car in full_starting_classification.ordered_cars if not car.retired))
        race_control = self._race_control.status

        for entry in active_entries:
            runtime = self._runtimes[entry.car_id]
            state = runtime.strategy_state
            if state.lap != self._lap:
                raise RuntimeError("car state is not synchronized with shared lap")
            if actions[entry.car_id] not in legal_race_actions(self.config, state):
                raise ValueError(
                    f"action is not legal for {entry.car_id} on lap "
                    f"{self._lap}: {actions[entry.car_id]!r}"
                )

        following_context = {
            car.car_id: (
                starting_classification.ordered_cars[index - 1].car_id if index else None,
                car.gap_to_car_ahead,
            )
            for index, car in enumerate(starting_classification.ordered_cars)
        }
        outcomes = {
            entry.car_id: transition(
                self.config,
                self._runtimes[entry.car_id].strategy_state,
                actions[entry.car_id],
                self._actual_performances[entry.car_id],
                race_control,
                car_ahead_id=following_context[entry.car_id][0],
                starting_gap=following_context[entry.car_id][1],
            )
            for entry in active_entries
        }
        # Starting-pair assessments support controlled and legacy comparison
        # paths. The field resolver applies dynamic priority on GREEN below.
        assessments = []
        if self.config.passing.mode is not PassingMode.DISABLED:
            ordered = starting_classification.ordered_cars
            for defender, attacker in zip(ordered, ordered[1:]):
                assessment = assess_pass(
                    self.config.passing, self.config.track_interactions,
                    race_control.state, attacker.gap_to_car_ahead,
                    outcomes[defender.car_id].lap_time.clean_air_time
                    - outcomes[attacker.car_id].lap_time.clean_air_time,
                    outcomes[attacker.car_id].following_effect,
                    attacker_pits=isinstance(actions[attacker.car_id], Pit),
                    defender_pits=isinstance(actions[defender.car_id], Pit),
                )
                assessments.append((attacker.car_id, defender.car_id, assessment))
        forecast = traffic_forecast(
            self.config.background_traffic, race_control.state,
            self._lap, self.config.race_laps,
        )
        # Stable identity order keeps draws independent of entry tuple order.
        sampled = {
            car_id: self._traffic.sample(self._lap, forecast)
            for car_id in sorted(actions) if isinstance(actions[car_id], Pit)
        }
        for car_id, outcome in outcomes.items():
            pending = self._pending_traffic.get(car_id)
            loss = pending.delay_on(race_control.state) if pending else 0.0
            outcomes[car_id] = replace(outcome, lap_time=replace(
                outcome.lap_time, background_traffic_loss=loss,
            ))
        field_timings = ()
        if (self.config.passing.resolve_three_car_interactions
                and self.config.passing.mode is not PassingMode.DISABLED
                and self.config.track_interactions.enabled
                and race_control.state is RaceControlState.GREEN):
            outcomes, passing_outcomes, field_timings = resolve_field_interactions(
                self.config, self._passing,
                tuple(car.car_id for car in starting_classification.ordered_cars),
                {car: self._runtimes[car].elapsed_time for car in actions},
                {car: self._runtimes[car].strategy_state for car in actions},
                outcomes,
            )
        else:
            passing_outcomes = tuple(
                self._passing.resolve(attacker, defender, assessment)
                for attacker, defender, assessment in assessments
            )
            eligible = [item for item in passing_outcomes if item.assessment.eligible]
            for index, selected in enumerate(passing_outcomes):
                if not selected.assessment.eligible:
                    continue
                reason = None
                apply_timing = (
                    self.config.passing.apply_successful_passes if selected.branch is PassBranch.PASS
                    else self.config.passing.apply_failed_passes
                )
                if not apply_timing:
                    reason = "DIAGNOSTIC_ONLY"
                elif len(eligible) != 1:
                    reason = "MULTIPLE_ELIGIBLE_PAIRS"
                else:
                    pair = (selected.attacker_id, selected.defender_id)
                    elapsed = {car: self._runtimes[car].elapsed_time for car in actions}
                    # Three-car following and position conflicts await Phase 5.8.
                    if any(
                        min(abs(elapsed[other] - elapsed[car]) for car in pair)
                        <= self.config.track_interactions.following_threshold_seconds
                        for other in elapsed if other not in pair
                    ):
                        reason = "THIRD_CAR_FOLLOWING"
                    else:
                        if selected.branch is PassBranch.PASS:
                            proposed, applied = resolve_successful_pass(
                                self.config, selected, elapsed,
                                {car: runtime.strategy_state for car, runtime in self._runtimes.items()},
                                outcomes,
                            )
                        else:
                            proposed, applied = resolve_failed_pass(self.config, selected, elapsed, outcomes)
                        expected = [car.car_id for car in starting_classification.ordered_cars]
                        if selected.branch is PassBranch.PASS:
                            left, right = expected.index(pair[0]), expected.index(pair[1])
                            expected[left], expected[right] = expected[right], expected[left]
                        projected = sorted(expected, key=lambda car: elapsed[car] + proposed[car].immediate_time)
                        if projected != expected:
                            reason = "THIRD_CAR_ORDER_CONFLICT"
                        else:
                            outcomes = proposed
                            passing_outcomes = passing_outcomes[:index] + (applied,) + passing_outcomes[index + 1:]
                if reason is not None:
                    deferred = replace(selected, deferred_reason=reason)
                    passing_outcomes = passing_outcomes[:index] + (deferred,) + passing_outcomes[index + 1:]
        new_runtimes = {car: runtime for car, runtime in self._runtimes.items()
                        if runtime.retirement_lap is not None}
        car_results: list[CarLapResult] = []
        for entry in active_entries:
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
                race_control_state=race_control.state,
                time_breakdown=outcome.lap_time,
                pit_loss=outcome.pit_loss,
                wear_increment_units=outcome.wear_increment_units,
                total_time=outcome.immediate_time,
                cumulative_time=cumulative_time,
                resulting_state=outcome.next_state,
                following_effect=outcome.following_effect,
                sampled_traffic=sampled.get(entry.car_id),
                resolved_traffic=self._pending_traffic.get(entry.car_id),
            )
            new_runtimes[entry.car_id] = CarRuntimeState(
                car_id=entry.car_id,
                strategy_state=outcome.next_state,
                elapsed_time=cumulative_time,
                lap_history=old.lap_history + (record,),
            )
            car_results.append(CarLapResult(entry.car_id, record))

        completed_lap = self._lap
        self._pending_traffic = {key: event for key, event in sampled.items() if event is not None}
        self._runtimes = new_runtimes
        previous_order = tuple(
            car.car_id for car in starting_classification.ordered_cars
        )
        classification_order = previous_order
        if race_control.state is RaceControlState.SAFETY_CAR:
            classification_order = self._compress_safety_car_field(
                previous_order,
                race_control.ending_this_lap,
            )
            car_results = [
                CarLapResult(entry.car_id, self._runtimes[entry.car_id].lap_history[-1])
                for entry in active_entries
            ]
        # Boundary retirement convention: this lap's actions/physics complete,
        # then the retirement is announced before the next decisions. No SC/VSC
        # is triggered: those remain the independent background-field process.
        lap_retirement_draws = []
        for entry in sorted(active_entries, key=lambda item: item.car_id):
            event = self._retirement.sample(entry.car_id, completed_lap,
                entry.retirement_risk.per_lap(self.config.race_laps))
            if event is not None:
                self._retirement_draws.append(event)
                lap_retirement_draws.append(event)
                if event.retired:
                    self._runtimes[entry.car_id] = replace(
                        self._runtimes[entry.car_id], retirement_lap=completed_lap)
                    self._pending_traffic.pop(entry.car_id, None)
        self._lap += 1
        self._finished = all(
            is_terminal(self.config, runtime.strategy_state) or runtime.retirement_lap is not None
            for runtime in self._runtimes.values()
        )
        self._classification = self._calculate_classification(
            classification_order,
            position_reference_order=previous_order,
        )
        self._race_control.advance_after_lap()
        result = MultiCarLapResult(
            completed_lap=completed_lap,
            starting_classification=full_starting_classification,
            car_results=tuple(car_results),
            ending_classification=self._require_classification(),
            observation=self.observe(),
            finished=self._finished,
            passing_outcomes=passing_outcomes,
            interaction_timings=field_timings,
            retirement_draws=tuple(lap_retirement_draws),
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
                        legal_finish=(runtime.retirement_lap is None and terminal_future_cost(self.config, state) == 0.0),
                        final_state=state,
                        lap_history=runtime.lap_history,
                        seeds=seed_metadata(self.config),
                        retired=runtime.retirement_lap is not None,
                        retirement_lap=runtime.retirement_lap,
                        physics_sample=self._physics_samples[entry.car_id],
                    ),
                )
            )
        return MultiCarRaceResult(
            tuple(car_results),
            tuple(self._history),
            self._require_classification(),
            seed_metadata(self.config),
            tuple(self._retirement_draws),
            tuple(sample for car, sample in sorted(self._physics_samples.items()) if sample is not None),
        )
