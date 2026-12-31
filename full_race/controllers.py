"""Controller boundaries and deterministic race orchestration."""

from dataclasses import dataclass
from enum import Enum
from typing import Protocol, runtime_checkable

from full_race.background_traffic import TrafficForecast, traffic_forecast
from full_race.interactions import calculate_following_effect
from full_race.game_evaluation import JointForecastBranch
from full_race.environment import TeamRaceObservation
from full_race.models import (
    CarPerformanceParameters,
    CompoundModel,
    DriverPaceMode,
    FullRaceConfig,
    Pit,
    RaceAction,
    RaceControlState,
    RaceControlStatus,
    SelectStartingTire,
    StayOut,
    StrategyState,
    TireInventory,
    TireSet,
    TrackInteractionParameters,
    WEAR_UNITS_PER_NORMAL_LAP,
    legal_race_actions,
)
from full_race.multi_car_environment import (
    CarTeamRaceObservation,
    MultiCarLapResult,
    MultiCarRaceEnvironment,
    MultiCarRaceResult,
)
from full_race.plan import FullRacePlan
from full_race.physics import shared_fuel_penalty, tire_degradation, warmup_penalty
from full_race.pit_windows import StopPitWindow, StrategyPitWindows
from full_race.solver import FullRaceStrategySolver
from full_race.race_control_strategy import (
    RaceControlActionEvaluation,
    RaceControlContinuationSolver,
)
from full_race.transitions import transition
from models import TireCompound


class PlanDeviationError(RuntimeError):
    """Raised when an observation no longer matches a fixed plan."""


class ControllerConfigurationError(ValueError):
    """Raised when controllers do not map one-to-one onto race entrants."""


class ControllerDecisionError(ValueError):
    """Raised when a controller returns a malformed or mismatched decision."""


class IllegalControllerActionError(ControllerDecisionError):
    """Raised when a well-formed controller action is not currently legal."""


class StrategyLabel(str, Enum):
    PLANNED = "PLANNED"
    EARLY_STOP = "EARLY_STOP"
    LATE_STOP = "LATE_STOP"
    UNDERCUT = "UNDERCUT"
    COVER = "COVER"
    OVERCUT = "OVERCUT"
    SAFETY_CAR_STOP = "SAFETY_CAR_STOP"
    VSC_STOP = "VSC_STOP"
    CONTROLLED_STAY_OUT = "CONTROLLED_STAY_OUT"
    RESTART_REPLAN = "RESTART_REPLAN"
    DAMAGE_STOP = "DAMAGE_STOP"
    FALLBACK = "FALLBACK"
    INDEPENDENT = "INDEPENDENT"


@dataclass(frozen=True)
class PreRaceTeamObservation:
    """Private information supplied for one car's starting-tire choice."""

    car_id: str
    display_name: str
    race_name: str
    race_laps: int
    available_tire_sets: tuple[TireSet, ...]
    compound_models: tuple[CompoundModel, ...]
    car_performance: CarPerformanceParameters
    track_interactions: TrackInteractionParameters
    configured_grid_position: int
    initial_time_offset: float
    public_grid: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True)
class StartingTireDecision:
    car_id: str
    action: SelectStartingTire
    reason: str

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("decision car_id must not be empty")
        if not isinstance(self.action, SelectStartingTire):
            raise TypeError("starting decision requires SelectStartingTire")
        if not isinstance(self.reason, str):
            raise TypeError("decision reason must be a string")


@dataclass(frozen=True)
class RaceDecision:
    car_id: str
    action: RaceAction
    reason: str
    strategy_label: StrategyLabel | None = None

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("decision car_id must not be empty")
        if not isinstance(self.action, (StayOut, Pit)):
            raise TypeError("race decision requires StayOut or Pit")
        if not isinstance(self.reason, str):
            raise TypeError("decision reason must be a string")
        if self.strategy_label is not None and not isinstance(
            self.strategy_label, StrategyLabel
        ):
            raise TypeError("strategy_label must be a StrategyLabel")


@dataclass(frozen=True)
class PaceDecision:
    """Private start-of-lap pace selection made before pit commitments."""

    car_id: str
    mode: DriverPaceMode
    reason: str

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("decision car_id must not be empty")
        if not isinstance(self.mode, DriverPaceMode):
            raise TypeError("pace decision requires DriverPaceMode")
        if not isinstance(self.reason, str):
            raise TypeError("pace reason must be a string")


@dataclass(frozen=True)
class PitDecision:
    """Stay-out or physical-set commitment made at the pit-entry stage."""

    car_id: str
    destination_set_id: str | None
    reason: str
    strategy_label: StrategyLabel | None = None

    def __post_init__(self) -> None:
        if not self.car_id.strip():
            raise ValueError("decision car_id must not be empty")
        if self.destination_set_id is not None and not self.destination_set_id.strip():
            raise ValueError("destination set ID must be non-empty when supplied")
        if not isinstance(self.reason, str):
            raise TypeError("pit reason must be a string")
        if self.strategy_label is not None and not isinstance(
            self.strategy_label, StrategyLabel
        ):
            raise TypeError("strategy_label must be a StrategyLabel")

    @property
    def pits(self) -> bool:
        return self.destination_set_id is not None


@dataclass(frozen=True)
class PublicCommittedPitDecision:
    """Current-lap commitment visible to eligible later-running cars."""

    car_id: str
    position: int
    pits: bool
    destination_compound: TireCompound | None


@dataclass(frozen=True)
class SequentialPitObservation:
    """Private base observation plus earlier commitments visible in this lap."""

    race: CarTeamRaceObservation
    earlier_decisions: tuple[PublicCommittedPitDecision, ...]


@dataclass(frozen=True)
class TrafficProjection:
    car_id: str
    rejoin_position: int
    car_ahead_id: str | None
    gap: float | None
    dirty_air_loss: float
    close_range_gain: float
    background_delay: float


@dataclass(frozen=True)
class TrafficPayoffBranch:
    probability: float
    predicted_times: tuple[tuple[str, float], ...]
    projections: tuple[TrafficProjection, ...]
    current_background_delays: tuple[tuple[str, float], ...]


def _traffic_branches(forecasts: dict[str, TrafficForecast]):
    """Independent Bernoulli branches; no random draws in a team evaluator."""
    branches = [(1.0, {})]
    for car_id, forecast in forecasts.items():
        choices = ((1 - forecast.probability, 0.0),
                   (forecast.probability, forecast.delay_seconds))
        branches = [
            (weight * probability, dict(delays, **{car_id: delay}))
            for weight, delays in branches for probability, delay in choices
            if probability > 0
        ]
    return branches


@dataclass(frozen=True)
class PredictedGameOutcome:
    """One joint-action leaf and its time-derived final classification."""

    predicted_times: tuple[tuple[str, float], ...]
    predicted_order: tuple[str, ...]
    chosen_actions: tuple[tuple[str, RaceAction], ...]
    expected_positions: tuple[tuple[str, float], ...] = ()
    traffic_branches: tuple[TrafficPayoffBranch, ...] = ()
    joint_branches: tuple[JointForecastBranch, ...] = ()

    @classmethod
    def from_times_and_actions(
        cls,
        predicted_times: tuple[tuple[str, float], ...],
        chosen_actions: tuple[tuple[str, RaceAction], ...],
    ) -> "PredictedGameOutcome":
        order_index = {car_id: index for index, (car_id, _) in enumerate(predicted_times)}
        ordered = tuple(
            car_id
            for car_id, _ in sorted(
                predicted_times,
                key=lambda item: (item[1], order_index[item[0]]),
            )
        )
        return cls(predicted_times, ordered, chosen_actions)

    def time_for(self, car_id: str) -> float:
        return next(time for candidate, time in self.predicted_times if candidate == car_id)

    def position_for(self, car_id: str) -> float:
        if self.expected_positions:
            return next(value for candidate, value in self.expected_positions if candidate == car_id)
        return self.predicted_order.index(car_id) + 1


@dataclass(frozen=True)
class GameActionEvaluation:
    """Resolved rational continuation after one candidate current-car action."""

    action: RaceAction
    outcome: PredictedGameOutcome


@dataclass(frozen=True)
class GameDecisionAnalysis:
    """Auditable current-player alternatives and selected game-tree branch."""

    lap: int
    car_id: str
    exact_own_state: bool
    perfect_prior_information: bool
    evaluations: tuple[GameActionEvaluation, ...]
    selected_action: RaceAction


@dataclass(frozen=True)
class RaceControlDecisionAnalysis:
    """Auditable independent replan under one public race-control status."""

    lap: int
    status: RaceControlStatus
    evaluations: tuple[RaceControlActionEvaluation, ...]
    selected_action: RaceAction
    original_plan_action: RaceAction

    @property
    def deviated_from_plan(self) -> bool:
        return self.selected_action != self.original_plan_action


@runtime_checkable
class RaceController(Protocol):
    """Common interface for fixed, rule-based, game-theory, and AI drivers."""

    @property
    def car_id(self) -> str:
        ...

    def choose_starting_tire(
        self,
        observation: PreRaceTeamObservation,
    ) -> StartingTireDecision:
        ...

    def choose_pace(
        self,
        observation: CarTeamRaceObservation,
    ) -> PaceDecision:
        ...

    def choose_pit(
        self,
        observation: SequentialPitObservation,
    ) -> PitDecision:
        ...


@dataclass(frozen=True)
class ControllerDecisionRecord:
    """Auditable controller request, explanation, and resulting public outcome."""

    lap: int | None
    car_id: str
    action: SelectStartingTire | RaceAction
    reason: str
    strategy_label: StrategyLabel | None
    legal: bool
    position_before: int | None = None
    gap_to_leader_before: float | None = None
    position_after: int | None = None
    gap_to_leader_after: float | None = None
    lap_time: float | None = None
    pit_loss: float | None = None
    decision_order: int | None = None
    pace_reason: str | None = None
    observed_current_lap_decisions: tuple[PublicCommittedPitDecision, ...] = ()
    race_control_state: RaceControlState = RaceControlState.GREEN
    race_control_ending_this_lap: bool = False
    is_restart: bool = False


@dataclass(frozen=True)
class ControlledRaceResult:
    environment_result: MultiCarRaceResult
    decision_log: tuple[ControllerDecisionRecord, ...]


class MultiCarRaceRunner:
    """Collect, validate, execute, and explain three controller decisions."""

    def __init__(
        self,
        environment: MultiCarRaceEnvironment,
        controllers: tuple[RaceController, ...],
    ) -> None:
        expected = tuple(entry.car_id for entry in environment.entries)
        received = tuple(controller.car_id for controller in controllers)
        if len(received) != len(set(received)):
            raise ControllerConfigurationError("controller car IDs must be unique")
        missing = sorted(set(expected) - set(received))
        unknown = sorted(set(received) - set(expected))
        if missing or unknown:
            raise ControllerConfigurationError(
                "controllers must map exactly to entrants; "
                f"missing={missing}, unknown={unknown}"
            )
        self.environment = environment
        by_id = {controller.car_id: controller for controller in controllers}
        self.controllers = tuple(by_id[car_id] for car_id in expected)
        self._decision_log: list[ControllerDecisionRecord] = []

    @property
    def decision_log(self) -> tuple[ControllerDecisionRecord, ...]:
        return tuple(self._decision_log)

    def _pre_race_observations(self) -> tuple[PreRaceTeamObservation, ...]:
        indexed_entries = tuple(enumerate(self.environment.entries))
        grid_order = sorted(
            indexed_entries,
            key=lambda item: (item[1].initial_time_offset, item[0]),
        )
        grid_positions = {
            entry.car_id: position
            for position, (_, entry) in enumerate(grid_order, start=1)
        }
        return tuple(
            PreRaceTeamObservation(
                car_id=entry.car_id,
                display_name=entry.display_name,
                race_name=self.environment.config.race_name,
                race_laps=self.environment.config.race_laps,
                available_tire_sets=self.environment.config.available_inventory.sets,
                compound_models=self.environment.config.compound_models,
                car_performance=entry.performance,
                track_interactions=self.environment.config.track_interactions,
                configured_grid_position=grid_positions[entry.car_id],
                initial_time_offset=entry.initial_time_offset,
                public_grid=tuple((item.car_id, item.initial_time_offset) for _, item in grid_order),
            )
            for entry in self.environment.entries
        )

    def start(self):
        """Collect and atomically apply all three starting-tire decisions."""
        observations = self._pre_race_observations()
        returned = tuple(
            controller.choose_starting_tire(observation)
            for controller, observation in zip(self.controllers, observations)
        )
        decisions = []
        for controller, observation, decision in zip(
            self.controllers, observations, returned
        ):
            if not isinstance(decision, StartingTireDecision):
                raise ControllerDecisionError(
                    f"{controller.car_id} returned the wrong starting decision type"
                )
            if decision.car_id != controller.car_id:
                raise ControllerDecisionError(
                    f"{controller.car_id} returned a decision for {decision.car_id}"
                )
            available = {tire.set_id for tire in observation.available_tire_sets}
            if decision.action.set_id not in available:
                self._decision_log.append(
                    ControllerDecisionRecord(
                        None,
                        decision.car_id,
                        decision.action,
                        decision.reason,
                        None,
                        False,
                    )
                )
                raise IllegalControllerActionError(
                    f"starting tire is not available for {decision.car_id}: "
                    f"{decision.action.set_id}"
                )
            decisions.append(decision)

        observation = self.environment.reset(
            {decision.car_id: decision.action for decision in decisions}
        )
        for decision in decisions:
            classified = observation.shared.classification.for_car(decision.car_id)
            self._decision_log.append(
                ControllerDecisionRecord(
                    lap=None,
                    car_id=decision.car_id,
                    action=decision.action,
                    reason=decision.reason,
                    strategy_label=None,
                    legal=True,
                    position_after=classified.position,
                    gap_to_leader_after=classified.gap_to_leader,
                )
            )
        return observation

    def step(self) -> MultiCarLapResult:
        """Collect simultaneous pace and sequential pit decisions atomically."""
        if not self.environment.has_started:
            raise RuntimeError("controlled race must be started before stepping")
        snapshot = self.environment.observe()
        if snapshot.shared.finished:
            raise RuntimeError("cannot step a finished controlled race")

        controllers_by_id = {
            controller.car_id: controller for controller in self.controllers
        }
        team_views = {
            controller.car_id: snapshot.for_car(controller.car_id)
            for controller in self.controllers
        }

        # Pace affects the whole lap, so every car selects it from the same
        # snapshot before any current-lap pit commitment is disclosed.
        pace_decisions: dict[str, PaceDecision] = {}
        for controller in self.controllers:
            if controller.car_id not in self.environment.active_car_ids:
                continue
            decision = controller.choose_pace(team_views[controller.car_id])
            if not isinstance(decision, PaceDecision):
                raise ControllerDecisionError(
                    f"{controller.car_id} returned the wrong pace decision type"
                )
            if decision.car_id != controller.car_id:
                raise ControllerDecisionError(
                    f"{controller.car_id} returned a decision for {decision.car_id}"
                )
            enabled_modes = {
                action.mode for action in team_views[controller.car_id].own.legal_actions
            }
            if decision.mode not in enabled_modes:
                raise IllegalControllerActionError(
                    f"pace mode is not legal for {decision.car_id} on lap "
                    f"{snapshot.shared.lap}: {decision.mode.value}"
                )
            pace_decisions[decision.car_id] = decision

        combined: dict[str, RaceDecision] = {}
        visible_by_car: dict[str, tuple[PublicCommittedPitDecision, ...]] = {}
        decision_order: dict[str, int] = {}
        committed: list[tuple[PublicCommittedPitDecision, float]] = []
        ordered = snapshot.shared.classification.ordered_cars
        for order, classified in enumerate(ordered, start=1):
            if classified.retired:
                continue
            car_id = classified.car_id
            controller = controllers_by_id[car_id]
            team_view = team_views[car_id]
            visible = tuple(
                public
                for public, earlier_gap_to_leader in committed
                if (
                    classified.gap_to_leader - earlier_gap_to_leader
                    + self.environment.TIMING_TIE_TOLERANCE
                    >= self.environment.config.pit_reaction_time_seconds
                )
            )
            sequential_view = SequentialPitObservation(team_view, visible)
            pit_decision = controller.choose_pit(sequential_view)
            if not isinstance(pit_decision, PitDecision):
                raise ControllerDecisionError(
                    f"{car_id} returned the wrong pit decision type"
                )
            if pit_decision.car_id != car_id:
                raise ControllerDecisionError(
                    f"{car_id} returned a decision for {pit_decision.car_id}"
                )

            pace = pace_decisions[car_id]
            action: RaceAction
            if pit_decision.pits:
                action = Pit(pit_decision.destination_set_id, pace.mode)
            else:
                action = StayOut(pace.mode)
            decision = RaceDecision(
                car_id,
                action,
                pit_decision.reason,
                pit_decision.strategy_label,
            )
            if action not in team_view.own.legal_actions:
                self._decision_log.append(
                    ControllerDecisionRecord(
                        lap=snapshot.shared.lap,
                        car_id=car_id,
                        action=action,
                        reason=decision.reason,
                        strategy_label=decision.strategy_label,
                        legal=False,
                        position_before=classified.position,
                        gap_to_leader_before=classified.gap_to_leader,
                        decision_order=order,
                        pace_reason=pace.reason,
                        observed_current_lap_decisions=visible,
                        race_control_state=snapshot.shared.race_control.state,
                        race_control_ending_this_lap=(
                            snapshot.shared.race_control.ending_this_lap
                        ),
                        is_restart=snapshot.shared.race_control.is_restart,
                    )
                )
                raise IllegalControllerActionError(
                    f"controller action is not legal for {car_id} on "
                    f"lap {snapshot.shared.lap}: {action!r}"
                )

            destination_compound = None
            if pit_decision.destination_set_id is not None:
                destination_compound = next(
                    tire.compound
                    for tire in team_view.own.remaining_tire_sets
                    if tire.set_id == pit_decision.destination_set_id
                )
            public = PublicCommittedPitDecision(
                car_id=car_id,
                position=classified.position,
                pits=pit_decision.pits,
                destination_compound=destination_compound,
            )
            committed.append((public, classified.gap_to_leader))
            combined[car_id] = decision
            visible_by_car[car_id] = visible
            decision_order[car_id] = order

        result = self.environment.step(
            {car_id: decision.action for car_id, decision in combined.items()}
        )
        for car_id, decision in combined.items():
            before = result.starting_classification.for_car(decision.car_id)
            after = result.ending_classification.for_car(decision.car_id)
            lap = result.for_car(decision.car_id).record
            self._decision_log.append(
                ControllerDecisionRecord(
                    lap=result.completed_lap,
                    car_id=decision.car_id,
                    action=decision.action,
                    reason=decision.reason,
                    strategy_label=decision.strategy_label,
                    legal=True,
                    position_before=before.position,
                    gap_to_leader_before=before.gap_to_leader,
                    position_after=after.position,
                    gap_to_leader_after=after.gap_to_leader,
                    lap_time=lap.total_time,
                    pit_loss=lap.pit_loss,
                    decision_order=decision_order[car_id],
                    pace_reason=pace_decisions[car_id].reason,
                    observed_current_lap_decisions=visible_by_car[car_id],
                    race_control_state=snapshot.shared.race_control.state,
                    race_control_ending_this_lap=(
                        snapshot.shared.race_control.ending_this_lap
                    ),
                    is_restart=snapshot.shared.race_control.is_restart,
                )
            )
        return result

    def run_to_finish(self) -> ControlledRaceResult:
        """Start if needed and run valid controller decisions to the finish."""
        if not self.environment.has_started:
            self.start()
        while not self.environment.finished:
            self.step()
        return ControlledRaceResult(
            self.environment.result(),
            tuple(self._decision_log),
        )


class FixedPlanController:
    """Return the exact Bellman action stored for each observed race lap."""

    def __init__(self, plan: FullRacePlan, strict_wear: bool = True) -> None:
        self.plan = plan
        self.strict_wear = strict_wear
        self._planned_laps = {lap.lap: lap for lap in plan.laps}
        if len(self._planned_laps) != len(plan.laps):
            raise ValueError("fixed plan contains duplicate lap numbers")

    def starting_tire_action(self) -> SelectStartingTire:
        return SelectStartingTire(self.plan.starting_tire_set_id)

    def choose_action(self, observation: TeamRaceObservation) -> RaceAction:
        """Validate the own-team observation and return this lap's plan action."""
        lap = observation.public.lap
        planned = self._planned_laps.get(lap)
        if planned is None:
            raise PlanDeviationError(f"fixed plan has no action for lap {lap}")
        if observation.public.finished:
            raise PlanDeviationError("fixed plan was asked to act after the finish")
        if observation.current_tire_set_id != planned.tire_set_id:
            raise PlanDeviationError(
                f"lap {lap}: expected tire set {planned.tire_set_id}, observed "
                f"{observation.current_tire_set_id}"
            )
        if observation.public.current_compound != planned.compound:
            raise PlanDeviationError(
                f"lap {lap}: expected {planned.compound.value}, observed "
                f"{observation.public.current_compound.value}"
            )
        if observation.physical_tire_age != planned.tire_age_at_start:
            raise PlanDeviationError(
                f"lap {lap}: expected tire age {planned.tire_age_at_start}, "
                f"observed {observation.physical_tire_age}"
            )
        if self.strict_wear and observation.effective_wear_units != planned.effective_wear_units_at_start:
            raise PlanDeviationError(
                f"lap {lap}: expected effective wear "
                f"{planned.effective_wear_units_at_start}, observed "
                f"{observation.effective_wear_units}"
            )
        if planned.action not in observation.legal_actions:
            raise PlanDeviationError(
                f"lap {lap}: planned action is no longer legal: {planned.action!r}"
            )
        return planned.action


class FixedPlanRaceController:
    """Expose one recovered Bellman plan through the multi-car controller API."""

    def __init__(self, car_id: str, plan: FullRacePlan, strict_wear: bool = True) -> None:
        if not car_id.strip():
            raise ValueError("car_id must not be empty")
        expected_laps = tuple(range(1, len(plan.laps) + 1))
        actual_laps = tuple(lap.lap for lap in plan.laps)
        if actual_laps != expected_laps:
            raise ValueError("fixed plan must contain one ordered action per lap")
        if not plan.laps:
            raise ValueError("fixed plan must contain at least one lap")
        if plan.laps[0].tire_set_id != plan.starting_tire_set_id:
            raise ValueError("fixed plan first lap does not use its starting set")
        self._car_id = car_id
        self.plan = plan
        self._validator = FixedPlanController(plan, strict_wear=strict_wear)

    @property
    def car_id(self) -> str:
        return self._car_id

    def choose_starting_tire(
        self,
        observation: PreRaceTeamObservation,
    ) -> StartingTireDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"fixed controller {self.car_id} received pre-race view for "
                f"{observation.car_id}"
            )
        if observation.race_laps != len(self.plan.laps):
            raise PlanDeviationError(
                f"fixed plan has {len(self.plan.laps)} laps but environment has "
                f"{observation.race_laps}"
            )
        if observation.car_performance != self.plan.car_performance:
            raise PlanDeviationError(
                "fixed plan car performance differs from assigned entrant"
            )

        inventory = {tire.set_id: tire for tire in observation.available_tire_sets}
        required_sets = {self.plan.starting_tire_set_id}
        required_sets.update(stop.to_tire_set_id for stop in self.plan.pit_stops)
        missing = sorted(required_sets - set(inventory))
        if missing:
            raise PlanDeviationError(
                f"fixed plan requires unavailable tire sets: {missing}"
            )
        starting_tire = inventory[self.plan.starting_tire_set_id]
        if starting_tire.compound != self.plan.starting_compound:
            raise PlanDeviationError(
                "fixed plan starting set has the wrong configured compound"
            )
        for stop in self.plan.pit_stops:
            if inventory[stop.to_tire_set_id].compound != stop.to_compound:
                raise PlanDeviationError(
                    f"fixed plan set {stop.to_tire_set_id} has the wrong compound"
                )

        family = " -> ".join(compound.value for compound in self.plan.compound_sequence)
        return StartingTireDecision(
            car_id=self.car_id,
            action=self._validator.starting_tire_action(),
            reason=(
                f"Fixed plan: start on {self.plan.starting_compound.value} "
                f"{self.plan.starting_tire_set_id} for {family}"
            ),
        )

    def choose_action(
        self,
        observation: CarTeamRaceObservation,
    ) -> RaceDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"fixed controller {self.car_id} received race view for "
                f"{observation.car_id}"
            )
        action = self._validator.choose_action(observation.own)
        planned = self.plan.laps[observation.shared.lap - 1]
        if isinstance(action, Pit):
            destination = next(
                stop
                for stop in self.plan.pit_stops
                if stop.pit_lap == observation.shared.lap
            )
            reason = (
                f"Fixed plan lap {observation.shared.lap}: pit from "
                f"{planned.compound.value} {planned.tire_set_id} to "
                f"{destination.to_compound.value} {destination.to_tire_set_id} "
                f"in {action.mode.value} mode"
            )
        else:
            reason = (
                f"Fixed plan lap {observation.shared.lap}: stay out on "
                f"{planned.compound.value} {planned.tire_set_id} in "
                f"{action.mode.value} mode"
            )
        return RaceDecision(
            car_id=self.car_id,
            action=action,
            reason=reason,
            strategy_label=StrategyLabel.PLANNED,
        )

    def choose_pace(
        self,
        observation: CarTeamRaceObservation,
    ) -> PaceDecision:
        decision = self.choose_action(observation)
        return PaceDecision(
            self.car_id,
            decision.action.mode,
            f"Fixed plan pace: {decision.action.mode.value}",
        )

    def choose_pit(
        self,
        observation: SequentialPitObservation,
    ) -> PitDecision:
        decision = self.choose_action(observation.race)
        destination = (
            decision.action.set_id if isinstance(decision.action, Pit) else None
        )
        return PitDecision(
            self.car_id,
            destination,
            decision.reason,
            decision.strategy_label,
        )


class PlanAwareReactiveController:
    """Follow one DP plan and advance stops only for credible undercuts."""

    def __init__(
        self,
        car_id: str,
        config: FullRaceConfig,
        pit_windows: StrategyPitWindows,
        starting_time_tolerance: float = 2.0,
    ) -> None:
        if not car_id.strip():
            raise ValueError("car_id must not be empty")
        if len(pit_windows.reference_plan.laps) != config.race_laps:
            raise ValueError("reference plan length does not match race configuration")
        if len(pit_windows.stops) != len(pit_windows.reference_plan.pit_stops):
            raise ValueError("pit windows must cover every reference-plan stop")
        if pit_windows.family != pit_windows.reference_plan.compound_sequence:
            raise ValueError("pit-window family does not match its reference plan")

        self._car_id = car_id
        self.config = config
        self.plan = pit_windows.reference_plan
        self.pit_windows = pit_windows
        self.starting_time_tolerance = starting_time_tolerance
        self._planned_laps = {lap.lap: lap for lap in self.plan.laps}
        self._previous_observation: CarTeamRaceObservation | None = None
        self._covered_stop_numbers: set[int] = set()
        self._suppressed_pit_laps: set[int] = set()

    @property
    def car_id(self) -> str:
        return self._car_id

    def choose_starting_tire(
        self,
        observation: PreRaceTeamObservation,
    ) -> StartingTireDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"reactive controller {self.car_id} received pre-race view for "
                f"{observation.car_id}"
            )
        if observation.race_laps != self.config.race_laps:
            raise PlanDeviationError("reactive plan race length does not match environment")
        if observation.car_performance != self.plan.car_performance:
            raise PlanDeviationError(
                "reactive plan car performance differs from assigned entrant"
            )
        from full_race.starting_game import starting_plans, reactive_start
        from full_race.pit_windows import calculate_plan_pit_windows
        chosen, eligible, stream = reactive_start(
            starting_plans(self.config, observation.car_performance),
            self.config.race_seed if self.config.race_seed is not None else 0,
            self.car_id, self.starting_time_tolerance)
        self.starting_choice_metadata = dict(tolerance=self.starting_time_tolerance,
            eligible=tuple(p.starting_tire_set_id for p in eligible), derived_seed=stream,
            derivation_version='sha256-v1', selected=chosen.starting_tire_set_id)
        self.plan = chosen
        self.pit_windows = calculate_plan_pit_windows(self.config, chosen)
        self._planned_laps = {lap.lap: lap for lap in chosen.laps}
        available = {tire.set_id for tire in observation.available_tire_sets}
        if self.plan.starting_tire_set_id not in available:
            raise PlanDeviationError("reactive plan starting tire is unavailable")
        self._previous_observation = None
        self._covered_stop_numbers.clear()
        self._suppressed_pit_laps.clear()
        return StartingTireDecision(
            self.car_id,
            SelectStartingTire(self.plan.starting_tire_set_id),
            f"Random start within {self.starting_time_tolerance}s of fastest: "
            f"{self.plan.starting_tire_set_id}; derived seed {stream}",
        )

    def _estimated_lap_time(
        self,
        lap: int,
        compound,
        effective_wear_units: int,
        warmup_step: int,
        mode: DriverPaceMode,
    ) -> float:
        model = self.config.compound_model(compound)
        performance = self.plan.car_performance
        mode_model = self.config.pace_mode_model(mode)
        wear = effective_wear_units / WEAR_UNITS_PER_NORMAL_LAP
        return (
            self.config.track_base_time
            + shared_fuel_penalty(self.config, lap)
            + model.pace_offset
            + performance.clean_air_pace_offset
            + mode_model.lap_time_adjustment
            + tire_degradation(model, wear) * performance.degradation_multiplier
            + warmup_penalty(model, warmup_step) * performance.warmup_multiplier
        )

    def _directly_trailing_pitter(
        self,
        observation: CarTeamRaceObservation,
    ):
        previous = self._previous_observation
        if previous is None or previous.shared.lap != observation.shared.lap - 1:
            return None
        own_previous = previous.shared.classification.for_car(self.car_id)
        trailing_position = own_previous.position + 1
        for current_rival in observation.competitors:
            if current_rival.retired:
                continue
            if not current_rival.last_lap_was_pit:
                continue
            try:
                previous_rival = next(
                    rival
                    for rival in previous.competitors
                    if rival.car_id == current_rival.car_id
                )
            except StopIteration:
                continue
            if previous_rival.position == trailing_position:
                return previous_rival, current_rival
        return None

    def _candidate_cover_action(
        self,
        window: StopPitWindow,
        lap: int,
    ) -> Pit | None:
        evaluation = next(
            (
                item
                for item in window.evaluations
                if item.candidate_lap == lap
            ),
            None,
        )
        if evaluation is None:
            return None
        action = evaluation.plan.laps[lap - 1].action
        return action if isinstance(action, Pit) else None

    def _cover_decision(
        self,
        observation: CarTeamRaceObservation,
    ) -> RaceDecision | None:
        lap = observation.shared.lap
        pitter = self._directly_trailing_pitter(observation)
        if pitter is None:
            return None
        previous_rival, current_rival = pitter

        for window in self.pit_windows.stops:
            if window.stop_number in self._covered_stop_numbers:
                continue
            if not (lap in window.broad_laps and lap < window.reference_lap):
                continue
            cover_action = self._candidate_cover_action(window, lap)
            if cover_action is None or cover_action not in observation.own.legal_actions:
                continue

            planned_action = self._planned_laps[lap].action
            stay_mode = planned_action.mode
            own_profile = self.config.compound_model(
                observation.own.public.current_compound
            ).warmup_profile
            own_warmup_step = (
                len(own_profile)
                if observation.own.public.stops_completed == 0
                else min(observation.own.public.tire_stint_laps, len(own_profile))
            )
            own_old_tire_lap = self._estimated_lap_time(
                lap,
                observation.own.public.current_compound,
                observation.own.effective_wear_units,
                own_warmup_step,
                stay_mode,
            )
            rival_fresh_lap = self._estimated_lap_time(
                lap,
                current_rival.current_compound,
                0,
                0,
                DriverPaceMode.NORMAL,
            )
            expected_gain = own_old_tire_lap - rival_fresh_lap
            prior_gap = previous_rival.gap_to_car_ahead
            if prior_gap is None or expected_gain + 1e-9 < prior_gap:
                continue

            self._covered_stop_numbers.add(window.stop_number)
            self._suppressed_pit_laps.add(window.reference_lap)
            return RaceDecision(
                self.car_id,
                cover_action,
                (
                    f"Cover {current_rival.display_name}: response lap {lap} is "
                    f"inside the broad pit window, prior gap {prior_gap:.3f}s, "
                    f"estimated one-lap undercut gain {expected_gain:.3f}s; "
                    f"advance stop {window.stop_number} from lap "
                    f"{window.reference_lap}"
                ),
                StrategyLabel.COVER,
            )
        return None

    def _legal_fallback(
        self,
        observation: CarTeamRaceObservation,
        intended: RaceAction,
    ) -> RaceDecision:
        legal = observation.own.legal_actions
        if intended in legal:
            return RaceDecision(
                self.car_id,
                intended,
                f"Follow the DP base plan on lap {observation.shared.lap}",
                StrategyLabel.PLANNED,
            )
        if isinstance(intended, Pit):
            legal_pits = tuple(action for action in legal if isinstance(action, Pit))
            if legal_pits:
                fallback = legal_pits[0]
                return RaceDecision(
                    self.car_id,
                    fallback,
                    (
                        f"Planned set {intended.set_id} is unavailable; use legal "
                        f"fallback {fallback.set_id}"
                    ),
                    StrategyLabel.FALLBACK,
                )
        legal_stays = tuple(action for action in legal if isinstance(action, StayOut))
        if not legal_stays:
            raise PlanDeviationError("reactive controller has no legal fallback action")
        fallback = next(
            (action for action in legal_stays if action.mode is intended.mode),
            legal_stays[0],
        )
        return RaceDecision(
            self.car_id,
            fallback,
            "Planned action is unavailable; use a legal stay-out fallback",
            StrategyLabel.FALLBACK,
        )

    def choose_action(
        self,
        observation: CarTeamRaceObservation,
    ) -> RaceDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"reactive controller {self.car_id} received view for "
                f"{observation.car_id}"
            )
        lap = observation.shared.lap
        planned = self._planned_laps.get(lap)
        if planned is None or observation.shared.finished:
            raise PlanDeviationError("reactive controller was asked to act off-plan")

        cover = self._cover_decision(observation)
        if cover is not None:
            decision = cover
        else:
            intended = planned.action
            if lap in self._suppressed_pit_laps and isinstance(intended, Pit):
                intended = StayOut(intended.mode)
            decision = self._legal_fallback(observation, intended)
        self._previous_observation = observation
        return decision

    def choose_pace(
        self,
        observation: CarTeamRaceObservation,
    ) -> PaceDecision:
        planned = self._planned_laps.get(observation.shared.lap)
        if planned is None:
            raise PlanDeviationError("reactive controller has no planned pace")
        return PaceDecision(
            self.car_id,
            planned.action.mode,
            f"DP base-plan pace: {planned.action.mode.value}",
        )

    def choose_pit(
        self,
        observation: SequentialPitObservation,
    ) -> PitDecision:
        decision = self.choose_action(observation.race)
        destination = (
            decision.action.set_id if isinstance(decision.action, Pit) else None
        )
        return PitDecision(
            self.car_id,
            destination,
            decision.reason,
            decision.strategy_label,
        )


class RaceControlAdaptiveController:
    """Minimize independent expected race time after every public update."""

    def __init__(
        self,
        car_id: str,
        config: FullRaceConfig,
        base_plan: FullRacePlan,
        continuation_solver: RaceControlContinuationSolver | None = None,
    ) -> None:
        if not car_id.strip():
            raise ValueError("car_id must not be empty")
        if len(base_plan.laps) != config.race_laps:
            raise ValueError("base plan length does not match race configuration")
        self._car_id = car_id
        self.config = config
        self.plan = base_plan
        self._owns_solver = continuation_solver is None
        self._solver = continuation_solver or RaceControlContinuationSolver(
            config, base_plan.car_performance
        )
        self._decision_history: list[RaceControlDecisionAnalysis] = []
        self._cached_key: tuple | None = None
        self._cached_decision: RaceDecision | None = None

    @property
    def car_id(self) -> str:
        return self._car_id

    @property
    def decision_history(self) -> tuple[RaceControlDecisionAnalysis, ...]:
        return tuple(self._decision_history)

    def choose_starting_tire(
        self,
        observation: PreRaceTeamObservation,
    ) -> StartingTireDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"adaptive controller {self.car_id} received pre-race view for "
                f"{observation.car_id}"
            )
        if observation.race_laps != self.config.race_laps:
            raise PlanDeviationError("adaptive plan race length does not match environment")
        if self._owns_solver:
            self._solver.clear_cache()
        self._decision_history.clear()
        self._cached_key = None
        self._cached_decision = None
        return StartingTireDecision(
            self.car_id,
            SelectStartingTire(self.plan.starting_tire_set_id),
            f"Start the Bellman base plan on {self.plan.starting_tire_set_id}",
        )

    def _strategy_state(self, observation: CarTeamRaceObservation) -> StrategyState:
        own = observation.own
        current = next(
            tire
            for tire in self.config.available_inventory.sets
            if tire.set_id == own.current_tire_set_id
        )
        profile_length = len(
            self.config.compound_model(current.compound).warmup_profile
        )
        warmup_step = (
            profile_length
            if own.public.stops_completed == 0
            else min(own.public.tire_stint_laps, profile_length)
        )
        return StrategyState(
            lap=own.public.lap,
            current_tire=current,
            current_tire_age=own.physical_tire_age,
            remaining_tires=TireInventory(own.remaining_tire_sets),
            compounds_used=own.compounds_used,
            stops_completed=own.public.stops_completed,
            warmup_step=warmup_step,
            effective_wear_units=own.effective_wear_units,
        )

    def _observation_key(self, observation: CarTeamRaceObservation) -> tuple:
        own = observation.own
        return (
            observation.shared.lap,
            observation.shared.race_control,
            own.current_tire_set_id,
            own.physical_tire_age,
            own.effective_wear_units,
            tuple(tire.set_id for tire in own.remaining_tire_sets),
            own.compounds_used,
        )

    def choose_action(self, observation: CarTeamRaceObservation) -> RaceDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"adaptive controller {self.car_id} received view for "
                f"{observation.car_id}"
            )
        if observation.shared.finished:
            raise PlanDeviationError("adaptive controller cannot act after the finish")
        key = self._observation_key(observation)
        if key == self._cached_key and self._cached_decision is not None:
            return self._cached_decision

        state = self._strategy_state(observation)
        result = self._solver.solve_state(state, observation.shared.race_control)
        if result.best_action is None or result.best_action not in observation.own.legal_actions:
            raise PlanDeviationError("adaptive continuation returned no legal action")
        planned = self.plan.laps[observation.shared.lap - 1].action
        status = observation.shared.race_control
        selected = result.best_action
        if isinstance(selected, Pit) and status.state is RaceControlState.SAFETY_CAR:
            label = StrategyLabel.SAFETY_CAR_STOP
        elif isinstance(selected, Pit) and status.state is RaceControlState.VSC:
            label = StrategyLabel.VSC_STOP
        elif isinstance(selected, StayOut) and status.state is not RaceControlState.GREEN:
            label = StrategyLabel.CONTROLLED_STAY_OUT
        elif status.is_restart:
            label = StrategyLabel.RESTART_REPLAN
        elif selected == planned:
            label = StrategyLabel.PLANNED
        else:
            label = StrategyLabel.INDEPENDENT

        selected_evaluation = next(
            item for item in result.evaluations if item.action == selected
        )
        stay_evaluations = tuple(
            item for item in result.evaluations if isinstance(item.action, StayOut)
        )
        stay_reference = min(
            (item.expected_total_time for item in stay_evaluations),
            default=selected_evaluation.expected_total_time,
        )
        improvement = stay_reference - selected_evaluation.expected_total_time
        decision = RaceDecision(
            self.car_id,
            selected,
            (
                f"Race-control replan on lap {observation.shared.lap}: "
                f"{status.state.value}, ending={status.ending_this_lap}, "
                f"restart={status.is_restart}; expected remaining "
                f"{selected_evaluation.expected_total_time:.3f}s, "
                f"gain versus best stay-out {improvement:+.3f}s"
            ),
            label,
        )
        self._decision_history.append(
            RaceControlDecisionAnalysis(
                observation.shared.lap,
                status,
                result.evaluations,
                selected,
                planned,
            )
        )
        self._cached_key = key
        self._cached_decision = decision
        return decision

    def choose_pace(self, observation: CarTeamRaceObservation) -> PaceDecision:
        decision = self.choose_action(observation)
        return PaceDecision(
            self.car_id,
            decision.action.mode,
            f"Adaptive continuation pace: {decision.action.mode.value}",
        )

    def choose_pit(self, observation: SequentialPitObservation) -> PitDecision:
        decision = self.choose_action(observation.race)
        destination = decision.action.set_id if isinstance(decision.action, Pit) else None
        return PitDecision(
            self.car_id,
            destination,
            decision.reason,
            decision.strategy_label,
        )


def estimate_public_remaining_tires(
    available: tuple[TireSet, ...],
    current: TireSet,
    seen: frozenset[TireCompound],
    stops_completed: int,
) -> TireInventory:
    """Estimate a rival's remaining inventory matching consumed sets = stops + 1."""
    consumed_ids: list[str] = [current.set_id]
    remaining = [t for t in available if t.set_id != current.set_id]
    # Consume one set for each other distinct compound already observed.
    for comp in sorted(seen, key=lambda c: c.value):
        if comp == current.compound:
            continue
        for idx, tire in enumerate(remaining):
            if tire.compound == comp:
                consumed_ids.append(tire.set_id)
                remaining.pop(idx)
                break
    # If stops_completed + 1 > len(consumed_ids), a compound was reused.
    target_consumed = stops_completed + 1
    while len(consumed_ids) < target_consumed and remaining:
        pick = next((i for i, t in enumerate(remaining) if t.compound in seen), 0)
        consumed_ids.append(remaining.pop(pick).set_id)
    return TireInventory(tuple(remaining))


class SequentialGameTheoryController:
    """Choose current pit actions by backward induction over DP-valued leaves."""

    def __init__(
        self,
        car_id: str,
        config: FullRaceConfig,
        base_plan: FullRacePlan,
    ) -> None:
        if not car_id.strip():
            raise ValueError("car_id must not be empty")
        if len(base_plan.laps) != config.race_laps:
            raise ValueError("base plan length does not match race configuration")
        self._car_id = car_id
        self.config = config
        self.plan = base_plan
        self._solver = FullRaceStrategySolver(config, base_plan.car_performance)
        self._seen_compounds: dict[str, set[TireCompound]] = {}
        self._decision_history: list[GameDecisionAnalysis] = []

    @property
    def car_id(self) -> str:
        return self._car_id

    @property
    def decision_history(self) -> tuple[GameDecisionAnalysis, ...]:
        return tuple(self._decision_history)

    def choose_starting_tire(
        self,
        observation: PreRaceTeamObservation,
    ) -> StartingTireDecision:
        if observation.car_id != self.car_id:
            raise PlanDeviationError(
                f"game controller {self.car_id} received pre-race view for "
                f"{observation.car_id}"
            )
        if observation.race_laps != self.config.race_laps:
            raise PlanDeviationError("game plan race length does not match environment")
        if observation.car_performance != self.plan.car_performance:
            raise PlanDeviationError(
                "game plan car performance differs from assigned entrant"
            )
        available = {tire.set_id for tire in observation.available_tire_sets}
        if self.plan.starting_tire_set_id not in available:
            raise PlanDeviationError("game plan starting tire is unavailable")
        self._seen_compounds.clear()
        self._decision_history.clear()
        return StartingTireDecision(
            self.car_id,
            SelectStartingTire(self.plan.starting_tire_set_id),
            f"Start game-theory base plan on {self.plan.starting_tire_set_id}",
        )

    def _remember_public_compounds(
        self,
        observation: CarTeamRaceObservation,
    ) -> None:
        self._seen_compounds.setdefault(self.car_id, set()).add(
            observation.own.public.current_compound
        )
        for rival in observation.competitors:
            self._seen_compounds.setdefault(rival.car_id, set()).add(
                rival.current_compound
            )

    def choose_pace(
        self,
        observation: CarTeamRaceObservation,
    ) -> PaceDecision:
        self._remember_public_compounds(observation)
        planned = self.plan.laps[observation.shared.lap - 1]
        return PaceDecision(
            self.car_id,
            planned.action.mode,
            f"Game baseline uses DP pace {planned.action.mode.value}",
        )

    def _warmup_step(self, compound: TireCompound, stint_laps: int, stops: int) -> int:
        length = len(self.config.compound_model(compound).warmup_profile)
        return length if stops == 0 else min(stint_laps, length)

    def _estimated_states(
        self,
        observation: CarTeamRaceObservation,
    ) -> dict[str, StrategyState]:
        own = observation.own
        own_tire = next(
            tire
            for tire in self.config.tire_sets
            if tire.set_id == own.current_tire_set_id
        )
        states = {
            self.car_id: StrategyState(
                lap=observation.shared.lap,
                current_tire=own_tire,
                current_tire_age=own.physical_tire_age,
                remaining_tires=TireInventory(own.remaining_tire_sets),
                compounds_used=own.compounds_used,
                stops_completed=own.public.stops_completed,
                warmup_step=self._warmup_step(
                    own.public.current_compound,
                    own.public.tire_stint_laps,
                    own.public.stops_completed,
                ),
                effective_wear_units=own.effective_wear_units,
            )
        }
        available = self.config.available_inventory.sets
        for rival in observation.competitors:
            seen = frozenset(self._seen_compounds.get(rival.car_id, ()))
            current = next(
                tire for tire in available if tire.compound == rival.current_compound
            )
            remaining = estimate_public_remaining_tires(
                available, current, seen, rival.stops_completed
            )
            states[rival.car_id] = StrategyState(
                lap=observation.shared.lap,
                current_tire=current,
                current_tire_age=current.initial_age + rival.tire_stint_laps,
                remaining_tires=remaining,
                compounds_used=seen,
                stops_completed=rival.stops_completed,
                warmup_step=self._warmup_step(
                    rival.current_compound,
                    rival.tire_stint_laps,
                    rival.stops_completed,
                ),
                effective_wear_units=(
                    current.initial_age + rival.tire_stint_laps
                )
                * WEAR_UNITS_PER_NORMAL_LAP,
            )
        return states

    def _base_action(self, car_id: str, state: StrategyState) -> RaceAction:
        mode = self._fixed_mode(car_id, state.lap)
        if car_id == self.car_id:
            planned = self.plan.laps[state.lap - 1].action
            intended = (
                Pit(planned.set_id, mode)
                if isinstance(planned, Pit)
                else StayOut(mode)
            )
            if intended in legal_race_actions(self.config, state):
                return intended
        result = self._solver.solve_state(state)
        if result.best_action is None:
            raise PlanDeviationError(f"no legal continuation for {car_id}")
        return (
            Pit(result.best_action.set_id, mode)
            if isinstance(result.best_action, Pit)
            else StayOut(mode)
        )

    def _fixed_mode(self, car_id: str, lap: int) -> DriverPaceMode:
        if car_id == self.car_id:
            return self.plan.laps[lap - 1].action.mode
        return DriverPaceMode.NORMAL

    def _candidate_actions(
        self,
        car_id: str,
        state: StrategyState,
    ) -> tuple[RaceAction, ...]:
        mode = self._fixed_mode(car_id, state.lap)
        candidates: list[RaceAction] = [StayOut(mode)]
        pit_sets: list[str] = []
        for action in legal_race_actions(self.config, state):
            if isinstance(action, Pit) and action.set_id not in pit_sets:
                pit_sets.append(action.set_id)
        candidates.extend(Pit(set_id, mode) for set_id in pit_sets)
        base = self._base_action(car_id, state)
        base_shape = (
            ("pit", base.set_id) if isinstance(base, Pit) else ("stay", None)
        )
        return tuple(
            sorted(
                candidates,
                key=lambda action: 0
                if (
                    ("pit", action.set_id)
                    if isinstance(action, Pit)
                    else ("stay", None)
                )
                == base_shape
                else 1,
            )
        )

    def _action_from_public_commitment(
        self,
        commitment: PublicCommittedPitDecision,
        state: StrategyState,
    ) -> RaceAction:
        mode = self._fixed_mode(commitment.car_id, state.lap)
        if not commitment.pits:
            return StayOut(mode)
        return next(
            Pit(tire.set_id, mode)
            for tire in state.remaining_tires.sets
            if tire.compound == commitment.destination_compound
        )

    def _leaf(
        self,
        order: tuple[str, ...],
        states: dict[str, StrategyState],
        elapsed: dict[str, float],
        actions: dict[str, RaceAction],
    ) -> PredictedGameOutcome:
        # Preserve the earlier clean-air baseline exactly when both features are off.
        active = self.config.track_interactions.enabled or self.config.background_traffic.enabled
        status = getattr(self, "_evaluation_status", RaceControlStatus()) if active else RaceControlStatus()
        pending = getattr(self, "_evaluation_pending", {}) if active else {}
        forecast = traffic_forecast(
            self.config.background_traffic, status.state,
            states[order[0]].lap, self.config.race_laps,
        )
        outcomes = {}
        for index, car_id in enumerate(order):
            ahead = order[index - 1] if index else None
            outcomes[car_id] = transition(
                self.config, states[car_id], actions[car_id],
                self.plan.car_performance, status,
                car_ahead_id=ahead if active else None,
                starting_gap=max(0.0, elapsed[car_id] - elapsed[ahead]) if active and ahead else None,
            )
        baseline = {
            car_id: elapsed[car_id] + result.immediate_time
            + self._solver.solve_state(result.next_state).remaining_time
            for car_id, result in outcomes.items()
        }
        has_next = states[order[0]].lap < self.config.race_laps
        future_forecasts = {
            car_id: forecast if isinstance(actions[car_id], Pit) and has_next else TrafficForecast()
            for car_id in order
        }
        # Pending events are resolved this lap; a controlled lap cancels their delay.
        current_forecasts = {
            car_id: pending.get(car_id, TrafficForecast())
            if status.state is RaceControlState.GREEN else TrafficForecast()
            for car_id in order
        }
        branches = []
        expected_times = {car_id: 0.0 for car_id in order}
        expected_positions = {car_id: 0.0 for car_id in order}
        for current_weight, current_delays in _traffic_branches(current_forecasts):
            projected_elapsed = {
                car_id: elapsed[car_id] + outcomes[car_id].immediate_time + current_delays[car_id]
                for car_id in order
            }
            rejoin_order = sorted(order, key=lambda car_id: (projected_elapsed[car_id], order.index(car_id)))
            effects = {}
            for index, car_id in enumerate(rejoin_order):
                ahead = rejoin_order[index - 1] if index else None
                gap = max(0.0, projected_elapsed[car_id] - projected_elapsed[ahead]) if ahead else None
                # One-lap traffic-time estimate only; do not forecast future traffic wear.
                effect = calculate_following_effect(
                    self.config.track_interactions, RaceControlState.GREEN,
                    100, ahead, gap,
                ) if has_next and status.state is RaceControlState.GREEN else None
                effects[car_id] = (index + 1, ahead, gap, effect)
            for future_weight, future_delays in _traffic_branches(future_forecasts):
                probability = current_weight * future_weight
                times = {}
                projections = []
                for car_id in order:
                    position, ahead, gap, effect = effects[car_id]
                    loss = effect.time_loss if effect else 0.0
                    gain = effect.close_range_time_gain if effect else 0.0
                    times[car_id] = baseline[car_id] + current_delays[car_id] + loss - gain + future_delays[car_id]
                    projections.append(TrafficProjection(
                        car_id, position, ahead, gap, loss, gain, future_delays[car_id],
                    ))
                final_order = sorted(order, key=lambda car_id: (times[car_id], order.index(car_id)))
                for car_id in order:
                    expected_times[car_id] += probability * times[car_id]
                    expected_positions[car_id] += probability * (final_order.index(car_id) + 1)
                branches.append(TrafficPayoffBranch(
                    probability, tuple(times.items()), tuple(projections), tuple(current_delays.items()),
                ))
        chosen = tuple((car_id, actions[car_id]) for car_id in order)
        result = PredictedGameOutcome.from_times_and_actions(tuple(expected_times.items()), chosen)
        return PredictedGameOutcome(
            result.predicted_times, result.predicted_order, chosen,
            tuple(expected_positions.items()) if active else (),
            tuple(branches) if active else (),
        )

    @staticmethod
    def _outcome_key(
        outcome: PredictedGameOutcome,
        car_id: str,
    ) -> tuple[float, float]:
        return outcome.position_for(car_id), outcome.time_for(car_id)

    def _later_car_can_see_all(
        self,
        classification,
        order: tuple[str, ...],
        index: int,
    ) -> bool:
        current = classification.for_car(order[index])
        return all(
            current.gap_to_leader
            - classification.for_car(order[earlier]).gap_to_leader
            + self.environment_tolerance()
            >= self.config.pit_reaction_time_seconds
            for earlier in range(index)
        )

    @staticmethod
    def environment_tolerance() -> float:
        return MultiCarRaceEnvironment.TIMING_TIE_TOLERANCE

    def _resolve_tree(
        self,
        classification,
        order: tuple[str, ...],
        states: dict[str, StrategyState],
        elapsed: dict[str, float],
        index: int,
        actions: dict[str, RaceAction],
    ) -> PredictedGameOutcome:
        if index == len(order):
            return self._leaf(order, states, elapsed, actions)
        car_id = order[index]
        if self._later_car_can_see_all(classification, order, index):
            candidates = self._candidate_actions(car_id, states[car_id])
        else:
            candidates = (self._base_action(car_id, states[car_id]),)
        best: PredictedGameOutcome | None = None
        for action in candidates:
            branch = dict(actions)
            branch[car_id] = action
            outcome = self._resolve_tree(
                classification,
                order,
                states,
                elapsed,
                index + 1,
                branch,
            )
            if best is None or self._outcome_key(
                outcome, car_id
            ) < self._outcome_key(best, car_id):
                best = outcome
        if best is None:
            raise PlanDeviationError("game tree contains no legal outcome")
        return best

    def _label_and_rival(
        self,
        observation: SequentialPitObservation,
        action: RaceAction,
        base: RaceAction,
    ) -> tuple[StrategyLabel, str | None]:
        earlier = observation.earlier_decisions
        pitter = next((item for item in reversed(earlier) if item.pits), None)
        nearest = earlier[-1] if earlier else None
        if pitter is not None:
            return (
                StrategyLabel.COVER if isinstance(action, Pit) else StrategyLabel.OVERCUT,
                pitter.car_id,
            )
        if nearest is not None and isinstance(action, Pit):
            return StrategyLabel.UNDERCUT, nearest.car_id
        if type(action) is type(base) and (
            not isinstance(action, Pit) or action.set_id == base.set_id
        ):
            return StrategyLabel.PLANNED, None
        return StrategyLabel.INDEPENDENT, None

    def choose_pit(
        self,
        observation: SequentialPitObservation,
    ) -> PitDecision:
        race = observation.race
        self._evaluation_status = race.shared.race_control
        self._evaluation_pending = {
            self.car_id: race.own.pending_traffic_forecast,
            **{rival.car_id: rival.pending_traffic_forecast for rival in race.competitors},
        }
        classification = race.shared.classification
        order = tuple(car.car_id for car in classification.ordered_cars)
        own_index = order.index(self.car_id)
        states = self._estimated_states(race)
        elapsed = {
            car_id: classification.for_car(car_id).cumulative_elapsed_time
            for car_id in order
        }
        base = self._base_action(self.car_id, states[self.car_id])

        # An incompletely informed follower must not condition on a hidden
        # current-lap action. It executes its independent DP/base-plan action.
        if len(observation.earlier_decisions) != own_index:
            selected = base
            analysis = GameDecisionAnalysis(
                race.shared.lap,
                self.car_id,
                True,
                False,
                (),
                selected,
            )
        else:
            prefix: dict[str, RaceAction] = {}
            commitments = {
                item.car_id: item for item in observation.earlier_decisions
            }
            for car_id in order[:own_index]:
                prefix[car_id] = self._action_from_public_commitment(
                    commitments[car_id], states[car_id]
                )
            evaluations = []
            for action in self._candidate_actions(self.car_id, states[self.car_id]):
                branch = dict(prefix)
                branch[self.car_id] = action
                outcome = self._resolve_tree(
                    classification,
                    order,
                    states,
                    elapsed,
                    own_index + 1,
                    branch,
                )
                evaluations.append(GameActionEvaluation(action, outcome))
            selected_evaluation = min(
                evaluations,
                key=lambda item: self._outcome_key(item.outcome, self.car_id),
            )
            selected = selected_evaluation.action
            analysis = GameDecisionAnalysis(
                race.shared.lap,
                self.car_id,
                True,
                True,
                tuple(evaluations),
                selected,
            )
        self._decision_history.append(analysis)

        if analysis.evaluations:
            label, rival = self._label_and_rival(observation, selected, base)
            chosen = next(
                item.outcome
                for item in analysis.evaluations
                if item.action == selected
            )
            position = chosen.position_for(self.car_id)
            own_time = chosen.time_for(self.car_id)
            reason = (
                f"Game tree selects {type(selected).__name__}: expected position {position:.3f} "
                f"at {own_time:.3f}s after rational later responses"
            )
        else:
            same_as_base = type(selected) is type(base) and (
                not isinstance(selected, Pit) or selected.set_id == base.set_id
            )
            label = (
                StrategyLabel.PLANNED
                if same_as_base
                else StrategyLabel.INDEPENDENT
            )
            rival = None
            reason = (
                "Current-lap earlier commitments are hidden by the reaction-time "
                "rule; follow the independent DP/base-plan action"
            )
        if rival is not None:
            reason += f" relative to {rival}"
        return PitDecision(
            self.car_id,
            selected.set_id if isinstance(selected, Pit) else None,
            reason,
            label,
        )


def format_controlled_race_result(result: ControlledRaceResult) -> str:
    """Format final classification and the pit decisions that shaped it."""
    lines = ["THREE-CAR CONTROLLED RACE", ""]
    classification = result.environment_result.final_classification
    for classified in classification.ordered_cars:
        car_result = result.environment_result.for_car(classified.car_id)
        pit_laps = tuple(
            record.lap
            for record in car_result.lap_history
            if isinstance(record.action, Pit)
        )
        gap = (
            "Leader"
            if classified.position == 1
            else f"+{classified.gap_to_leader:.3f} s"
        )
        if car_result.retired:
            gap = f"DNF lap {car_result.retirement_lap}"
        lines.extend(
            (
                f"P{classified.position} {classified.display_name} "
                f"({classified.car_id})",
                f"  Total: {car_result.total_time:.3f} s [{gap}]",
                "  Pit laps: "
                + (", ".join(str(lap) for lap in pit_laps) or "None"),
            )
        )

    pit_decisions = tuple(
        record
        for record in result.decision_log
        if record.lap is not None and isinstance(record.action, Pit)
    )
    if pit_decisions:
        lines.extend(("", "PIT DECISIONS"))
        for record in pit_decisions:
            lines.extend(
                (
                    f"Lap {record.lap} — {record.car_id}: "
                    f"P{record.position_before} -> P{record.position_after} "
                    f"[{record.race_control_state.value}"
                    + (" ENDING" if record.race_control_ending_this_lap else "")
                    + (" RESTART" if record.is_restart else "")
                    + "]",
                    f"  {record.reason}",
                )
            )
    return "\n".join(lines)
