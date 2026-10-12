"""Deterministic baseline controllers for the full-race environment."""

from full_race.environment import TeamRaceObservation
from full_race.models import RaceAction, SelectStartingTire
from full_race.plan import FullRacePlan


class PlanDeviationError(RuntimeError):
    """Raised when an observation no longer matches a fixed plan."""


class FixedPlanController:
    """Return the exact Bellman action stored for each observed race lap."""

    def __init__(self, plan: FullRacePlan) -> None:
        self.plan = plan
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
        if observation.effective_wear_units != planned.effective_wear_units_at_start:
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
