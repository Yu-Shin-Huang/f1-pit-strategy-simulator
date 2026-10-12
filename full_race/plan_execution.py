"""Check that recovered Bellman plans execute exactly in the environment."""

import math
from dataclasses import dataclass

from full_race.controllers import FixedPlanController
from full_race.environment import (
    EnvironmentResult,
    FullRaceEnvironment,
)
from full_race.models import (
    CarPerformanceParameters,
    FullRaceConfig,
    create_initial_state,
)
from full_race.plan import FullRacePlan, FullRacePlanComparison
from full_race.transitions import transition


class PlanExecutionError(AssertionError):
    """Raised when planned and environment-executed values disagree."""


@dataclass(frozen=True)
class PlanExecutionCheck:
    """Successful comparison between one plan and its environment execution."""

    starting_tire_set_id: str
    laps_checked: int
    planned_total_time: float
    environment_total_time: float
    final_state_matches: bool
    legal_finish: bool
    environment_result: EnvironmentResult

    @property
    def time_difference(self) -> float:
        return self.environment_total_time - self.planned_total_time

    @property
    def matches(self) -> bool:
        return (
            self.final_state_matches
            and self.legal_finish
            and math.isclose(
                self.planned_total_time,
                self.environment_total_time,
                rel_tol=1e-12,
                abs_tol=1e-9,
            )
        )


@dataclass(frozen=True)
class PlanComparisonExecutionCheck:
    """Execution checks for every legal conditional starting-tire plan."""

    plans: tuple[PlanExecutionCheck, ...]

    @property
    def matches(self) -> bool:
        return bool(self.plans) and all(check.matches for check in self.plans)


def _require_close(label: str, planned: float, executed: float) -> None:
    if not math.isclose(planned, executed, rel_tol=1e-12, abs_tol=1e-9):
        raise PlanExecutionError(
            f"{label} differs: planned {planned}, environment {executed}"
        )


def execute_plan_in_environment(
    config: FullRaceConfig,
    plan: FullRacePlan,
    car_performance: CarPerformanceParameters | None = None,
) -> PlanExecutionCheck:
    """Submit every fixed-plan action and verify the environment result."""
    if len(plan.laps) != config.race_laps:
        raise PlanExecutionError("plan length does not match configured race")

    performance = car_performance or plan.car_performance
    if performance != plan.car_performance:
        raise PlanExecutionError(
            "environment car performance differs from the plan profile"
        )

    controller = FixedPlanController(plan)
    environment = FullRaceEnvironment(config, performance)
    starting_action = controller.starting_tire_action()
    observation = environment.reset(starting_action)
    expected_state = create_initial_state(config, starting_action)

    for planned_lap in plan.laps:
        action = controller.choose_action(observation)
        expected = transition(config, expected_state, action, performance)
        executed = environment.step(action)
        record = executed.completed_lap

        exact_pairs = (
            ("lap", planned_lap.lap, record.lap),
            ("tire set", planned_lap.tire_set_id, record.tire_set_id),
            ("compound", planned_lap.compound, record.compound),
            ("tire age", planned_lap.tire_age_at_start, record.tire_age_at_start),
            (
                "effective wear",
                planned_lap.effective_wear_units_at_start,
                record.effective_wear_units_at_start,
            ),
            ("action", planned_lap.action, record.action),
            ("lap breakdown", planned_lap.time_breakdown, record.time_breakdown),
            (
                "wear increment",
                config.pace_mode_model(action.mode).wear_increment_units,
                record.wear_increment_units,
            ),
            ("resulting state", expected.next_state, record.resulting_state),
        )
        for label, planned_value, executed_value in exact_pairs:
            if planned_value != executed_value:
                raise PlanExecutionError(
                    f"lap {planned_lap.lap} {label} differs: planned "
                    f"{planned_value!r}, environment {executed_value!r}"
                )

        _require_close(
            f"lap {planned_lap.lap} pit loss",
            planned_lap.pit_loss,
            record.pit_loss,
        )
        _require_close(
            f"lap {planned_lap.lap} total",
            planned_lap.total_time,
            record.total_time,
        )
        _require_close(
            f"lap {planned_lap.lap} cumulative time",
            planned_lap.cumulative_time,
            record.cumulative_time,
        )
        expected_state = expected.next_state
        observation = executed.observation

    result = environment.result()
    _require_close(
        "final total time",
        plan.predicted_total_time,
        result.total_time,
    )
    final_state_matches = result.final_state == plan.final_state
    if not final_state_matches:
        raise PlanExecutionError("environment final state differs from plan")
    if not result.legal_finish:
        raise PlanExecutionError("environment execution did not finish legally")

    check = PlanExecutionCheck(
        starting_tire_set_id=plan.starting_tire_set_id,
        laps_checked=len(result.lap_history),
        planned_total_time=plan.predicted_total_time,
        environment_total_time=result.total_time,
        final_state_matches=final_state_matches,
        legal_finish=result.legal_finish,
        environment_result=result,
    )
    if not check.matches:
        raise PlanExecutionError("environment execution does not match plan")
    return check


def execute_plan_comparison_in_environment(
    config: FullRaceConfig,
    comparison: FullRacePlanComparison,
) -> PlanComparisonExecutionCheck:
    """Check every legal starting-compound plan in one comparison."""
    result = PlanComparisonExecutionCheck(
        tuple(
            execute_plan_in_environment(config, plan)
            for plan in comparison.plans
        )
    )
    if not result.matches:
        raise PlanExecutionError("one or more plans failed environment execution")
    return result
