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
    DriverPaceMode,
    FullRaceConfig,
    Pit,
    RaceAction,
    SelectStartingTire,
    StayOut,
    create_initial_state,
    legal_race_actions,
)
from full_race.optimizer import FullRaceOptimizer
from full_race.pit_windows import calculate_family_pit_windows
from full_race.plan import (
    FullRacePlan,
    FullRacePlanComparison,
    enumerate_compound_families,
    recover_all_plans,
    recover_best_family_plans,
    recover_k_best_plans,
)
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


@dataclass(frozen=True)
class PhaseTwoCompletionReport:
    """Executable evidence that every Phase 2 completion condition passed."""

    conditional_plans_returned: int
    exact_plans_returned: int
    family_plans_returned: int
    pit_window_plans_returned: int
    unique_plans_executed: int
    laps_executed: int
    illegal_actions_checked: int
    post_finish_rejections_checked: int
    invalid_start_rejections_checked: int
    maximum_time_difference: float

    @property
    def passed(self) -> bool:
        return (
            self.unique_plans_executed > 0
            and self.laps_executed > 0
            and self.illegal_actions_checked > 0
            and self.post_finish_rejections_checked == self.unique_plans_executed
            and self.invalid_start_rejections_checked == 1
            and self.maximum_time_difference <= 1e-9
        )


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


def _candidate_action_universe(config: FullRaceConfig) -> tuple[RaceAction, ...]:
    """Finite action universe used to challenge legality on reachable states."""
    set_ids = tuple(tire.set_id for tire in config.tire_sets) + ("__UNKNOWN__",)
    return tuple(StayOut(mode) for mode in DriverPaceMode) + tuple(
        Pit(set_id, mode) for set_id in set_ids for mode in DriverPaceMode
    )


def _verify_legality_and_execute_plan(
    config: FullRaceConfig,
    plan: FullRacePlan,
) -> tuple[PlanExecutionCheck, int, int]:
    """Execute one plan while challenging every rejected action at each lap."""
    environment = FullRaceEnvironment(config, plan.car_performance)
    starting_action = SelectStartingTire(plan.starting_tire_set_id)
    observation = environment.reset(starting_action)
    state = create_initial_state(config, starting_action)
    illegal_checks = 0

    for planned_lap in plan.laps:
        generated_legal = legal_race_actions(config, state)
        if generated_legal != observation.legal_actions:
            raise PlanExecutionError(
                f"lap {state.lap} environment and model legal actions differ"
            )

        for candidate in _candidate_action_universe(config):
            if candidate in generated_legal:
                continue
            try:
                transition(config, state, candidate, plan.car_performance)
            except ValueError:
                pass
            else:
                raise PlanExecutionError(
                    f"transition accepted generated-illegal action on lap "
                    f"{state.lap}: {candidate!r}"
                )

            before_observation = environment.observe()
            before_elapsed = environment.elapsed_time
            before_history = environment.history
            try:
                environment.step(candidate)
            except ValueError:
                pass
            else:
                raise PlanExecutionError(
                    f"environment accepted generated-illegal action on lap "
                    f"{state.lap}: {candidate!r}"
                )
            if (
                environment.observe() != before_observation
                or environment.elapsed_time != before_elapsed
                or environment.history != before_history
            ):
                raise PlanExecutionError("rejected action mutated the environment")
            illegal_checks += 1

        if planned_lap.action not in generated_legal:
            raise PlanExecutionError(
                f"returned plan contains an illegal action on lap {state.lap}"
            )
        expected = transition(
            config,
            state,
            planned_lap.action,
            plan.car_performance,
        )
        step = environment.step(planned_lap.action)
        if step.completed_lap.resulting_state != expected.next_state:
            raise PlanExecutionError("transition and environment next states differ")
        state = expected.next_state
        observation = step.observation

    try:
        transition(config, state, StayOut(), plan.car_performance)
    except ValueError:
        pass
    else:
        raise PlanExecutionError("transition accepted an action after the finish")
    try:
        environment.step(StayOut())
    except RuntimeError:
        pass
    else:
        raise PlanExecutionError("environment accepted an action after the finish")

    # Reuse the detailed execution validator for every lap field and time value.
    return execute_plan_in_environment(config, plan), illegal_checks, 1


def validate_phase_two_completion(
    config: FullRaceConfig,
    exact_k: int = 5,
) -> PhaseTwoCompletionReport:
    """Run the Phase 2 gate over every kind of plan the planner returns."""
    optimizer = FullRaceOptimizer(config)
    comparison = recover_all_plans(optimizer)
    exact = recover_k_best_plans(config, exact_k)
    family_count = len(enumerate_compound_families(config))
    families = recover_best_family_plans(config, family_count)
    windows = calculate_family_pit_windows(config, families)

    exact_plans = tuple(
        plan
        for ranking in exact.plans_by_starting_tire
        for plan in ranking.plans
    )
    window_plans = tuple(
        evaluation.plan
        for strategy in windows.strategies
        for stop in strategy.stops
        for evaluation in stop.evaluations
    )
    returned = (
        comparison.plans
        + exact_plans
        + tuple(ranked.plan for ranked in families.plans)
        + window_plans
    )

    unique: dict[tuple[str, tuple[RaceAction, ...]], FullRacePlan] = {}
    for plan in returned:
        key = (
            plan.starting_tire_set_id,
            tuple(lap.action for lap in plan.laps),
        )
        unique.setdefault(key, plan)

    invalid_environment = FullRaceEnvironment(config)
    invalid_start = SelectStartingTire("__UNKNOWN__")
    try:
        create_initial_state(config, invalid_start)
    except ValueError:
        pass
    else:
        raise PlanExecutionError("state builder accepted an invalid starting tire")
    try:
        invalid_environment.reset(invalid_start)
    except ValueError:
        pass
    else:
        raise PlanExecutionError("environment accepted an invalid starting tire")

    checks = []
    illegal_actions_checked = 0
    post_finish_checked = 0
    for plan in unique.values():
        check, illegal_count, finish_count = _verify_legality_and_execute_plan(
            config,
            plan,
        )
        checks.append(check)
        illegal_actions_checked += illegal_count
        post_finish_checked += finish_count

    report = PhaseTwoCompletionReport(
        conditional_plans_returned=len(comparison.plans),
        exact_plans_returned=len(exact_plans),
        family_plans_returned=len(families.plans),
        pit_window_plans_returned=len(window_plans),
        unique_plans_executed=len(unique),
        laps_executed=sum(check.laps_checked for check in checks),
        illegal_actions_checked=illegal_actions_checked,
        post_finish_rejections_checked=post_finish_checked,
        invalid_start_rejections_checked=1,
        maximum_time_difference=max(
            (abs(check.time_difference) for check in checks),
            default=math.inf,
        ),
    )
    if not report.passed:
        raise PlanExecutionError("Phase 2 completion gate failed")
    return report


def format_phase_two_completion(report: PhaseTwoCompletionReport) -> str:
    """Format the auditable result of the Phase 2 completion gate."""
    status = "PASS" if report.passed else "FAIL"
    return "\n".join(
        (
            f"PHASE 2 COMPLETION GATE: {status}",
            f"Conditional plans returned: {report.conditional_plans_returned}",
            f"Exact plans returned: {report.exact_plans_returned}",
            f"Family plans returned: {report.family_plans_returned}",
            f"Pit-window plans returned: {report.pit_window_plans_returned}",
            f"Unique plans executed: {report.unique_plans_executed}",
            f"Laps executed: {report.laps_executed}",
            f"Illegal actions rejected consistently: "
            f"{report.illegal_actions_checked}",
            f"Post-finish rejections checked: "
            f"{report.post_finish_rejections_checked}",
            f"Invalid starts rejected consistently: "
            f"{report.invalid_start_rejections_checked}",
            f"Maximum plan/environment time difference: "
            f"{report.maximum_time_difference:.12f} s",
        )
    )
