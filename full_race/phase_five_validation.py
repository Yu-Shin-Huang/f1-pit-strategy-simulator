"""Executable Phase 5.12 completion gate, not a Monte Carlo benchmark."""

import math
from collections import Counter
from dataclasses import dataclass, replace

from full_race.field_examples import run_field_example
from full_race.game_team_examples import game_team_config, run_game_teams
from full_race.models import (
    BackgroundTrafficParameters, CompoundModel, DriverPaceMode, PassingParameters,
    RaceControlEvent, RaceControlState, RaceRules, SelectStartingTire, TrackInteractionParameters,
)
from full_race.passing import PassBranch
from full_race.passing_report import validate_passing_probabilities, verify_passing_replay
from full_race.passing_sensitivity import PROFILES, evaluate_probability
from full_race.scenarios import get_full_race_scenario


class PhaseFiveValidationError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise PhaseFiveValidationError(message)


def _close(left, right):
    return math.isclose(left, right, rel_tol=0, abs_tol=1e-7)


@dataclass(frozen=True)
class PhaseFiveScenarioResult:
    name: str
    laps: int
    team_decisions: int
    evaluated_actions: int
    chance_branches: int
    hidden_prior_assumptions: int
    final_order: tuple[str, ...]
    final_gaps: tuple[float, ...]
    selected_paces: tuple[str, ...]
    legal_finishes: bool
    exact_replay: bool
    fresh_team_replay: bool


@dataclass(frozen=True)
class PhaseFiveValidationReport:
    scenarios: tuple[PhaseFiveScenarioResult, ...]
    physics_checks: tuple[str, ...]
    objective: str = '(expected finishing position, expected total race time)'


def audit_team_race(config, environment, teams, result):
    """Audit recorded alternatives independently of controller selection helpers."""
    _require(environment.finished, 'race did not finish')
    _require(len(teams) == len({id(team) for team in teams}) == 3, 'teams must be independent instances')
    _require(len(environment.history) == config.race_laps, 'missing joint laps')
    _require(all(car.legal_finish for _, car in result.environment_result.cars), 'illegal finish')
    _require(all(record.legal for record in result.decision_log), 'runner rejected a team decision')
    branches, actions, assumptions = 0, 0, 0
    modes = set()
    for lap in environment.history:
        validate_passing_probabilities(config, lap)
        _require(len(lap.car_results) == 3 and len({car.car_id for car in lap.car_results}) == 3, 'duplicate or missing car')
        participants = Counter(car for selected in lap.passing_outcomes if selected.applied_to_classification
                               for car in (selected.attacker_id, selected.defender_id))
        _require(all(count == 1 for count in participants.values()), 'car fought twice in one lap')
        for classified in lap.ending_classification.ordered_cars:
            record = lap.for_car(classified.car_id).record
            _require(record.lap == lap.completed_lap and record.resulting_state.lap == lap.completed_lap + 1, 'lap advancement mismatch')
            _require(_close(record.total_time, record.time_breakdown.total_time + record.pit_loss - record.gap_compression_gain),
                     'timing breakdown does not reconcile')
            _require(_close(classified.cumulative_elapsed_time, record.cumulative_time), 'classification/time mismatch')
            if classified.position > 1:
                ahead = lap.ending_classification.ordered_cars[classified.position - 2]
                _require(_close(classified.gap_to_car_ahead, record.cumulative_time - ahead.cumulative_elapsed_time), 'gap does not reconcile')
    for team in teams:
        _require(len(team.payoff_history) == 2 * config.race_laps, 'missing pace/pit payoff table')
        for lap_number in range(1, config.race_laps + 1):
            stages = [analysis.stage for analysis in team.payoff_history if analysis.lap == lap_number]
            _require(stages == ['PACE', 'PIT'], 'pace/pit protocol order mismatch')
        for analysis in team.payoff_history:
            lap = environment.history[analysis.lap - 1]
            record = lap.for_car(team.car_id).record
            own = dict(analysis.state_estimates)[team.car_id]
            _require(own.effective_wear_units == record.effective_wear_units_at_start, 'own wear estimate is not exact')
            _require(own.current_tire.set_id == record.tire_set_id and own.current_tire_age == record.tire_age_at_start, 'own tire observation mismatch')
            for rival, estimate in analysis.state_estimates:
                if rival != team.car_id:
                    public = lap.for_car(rival).record
                    _require(estimate.effective_wear_units == public.tire_age_at_start * 100,
                             'rival estimate must use declared public Normal-stint wear belief')
            _require(analysis.evaluations, 'empty payoff table')
            def cost(candidate):
                return round(candidate.outcome.position_for(team.car_id), 12), round(candidate.outcome.time_for(team.car_id), 9)
            best = min(analysis.evaluations, key=cost)
            _require(analysis.selected_action == best.action, 'team did not select minimum expected cost')
            _require(record.action.mode is analysis.selected_action.mode, 'environment did not execute chosen private pace')
            modes.add(record.action.mode.value)
            if analysis.stage == 'PACE':
                _require({candidate.action.mode for candidate in analysis.evaluations} == {model.mode for model in config.pace_mode_models},
                         'pace table omits an enabled mode')
                _require(not analysis.visible_commitments, 'private pace saw current-lap pit commitments')
            else:
                _require(record.action == analysis.selected_action, 'executed action differs from pit decision')
                ordered = lap.starting_classification.ordered_cars
                own_position = lap.starting_classification.for_car(team.car_id)
                earlier = ordered[:own_position.position - 1]
                visible = {car.car_id for car in earlier if own_position.gap_to_leader - car.gap_to_leader + 1e-9 >= config.pit_reaction_time_seconds}
                hidden = {car.car_id for car in earlier} - visible
                _require({item.car_id for item in analysis.visible_commitments} == visible, 'commitment visibility mismatch')
                _require({car for car, _ in analysis.assumed_prior_actions} == hidden, 'hidden commitment assumptions mismatch')
                assumptions += len(hidden)
            for candidate in analysis.evaluations:
                actions += 1
                forecast = candidate.outcome
                _require(forecast.joint_branches, 'missing chance-branch evidence')
                _require(_close(math.fsum(branch.probability for branch in forecast.joint_branches), 1), 'chance weights do not sum to one')
                for branch in forecast.joint_branches:
                    branches += 1
                    _require(0 < branch.probability <= 1 and len(set(branch.projected_order)) == 3, 'invalid chance branch')
                    _require(all(selected.draw is None for selected in branch.passing), 'payoff forecast consumed a passing draw')
                for car in (entry.car_id for entry in environment.entries):
                    time = math.fsum(branch.probability * dict(branch.projected_times)[car] for branch in forecast.joint_branches)
                    position = math.fsum(branch.probability * (branch.projected_order.index(car) + 1) for branch in forecast.joint_branches)
                    _require(math.isfinite(time) and _close(time, forecast.time_for(car)), 'weighted time mismatch')
                    _require(1 - 1e-9 <= position <= 3 + 1e-9 and _close(position, forecast.position_for(car)), 'weighted position mismatch')
    starts = {team.car_id: SelectStartingTire(team.plan.starting_tire_set_id) for team in teams}
    replay = verify_passing_replay(config, environment.entries, starts, environment.history)
    _require(replay.complete_race, 'only a prefix was replayed')
    return actions, branches, assumptions, tuple(sorted(modes))


def _physics_checks():
    checks = []
    failed, baseline = run_field_example(), run_field_example(battle_costs=False)
    for car in ('first', 'second'):
        _require(_close(failed.for_car(car).record.total_time - baseline.for_car(car).record.total_time, .1), 'both battle losses must apply')
    _require(failed.for_car('third').record == baseline.for_car('third').record, 'unrelated car received an artificial bonus')
    _require(_close(baseline.ending_classification.for_car('third').gap_to_leader
                    - failed.ending_classification.for_car('third').gap_to_leader, .1), 'third car did not gain naturally')
    checks.append('failed battle: both-car losses and natural Third Car gain')
    front = run_field_example((0, .25, .4), (0, -1, -2), success=True)
    _require(tuple(car.car_id for car in front.ending_classification.ordered_cars) == ('second', 'first', 'third'), 'front-pass order mismatch')
    _require(front.passing_outcomes[1].draw is None and not front.passing_outcomes[1].assessment.eligible, 'overlapping battle consumed a draw')
    third = next(timing for timing in front.interaction_timings if timing.car_id == 'third')
    _require(third.post_following.car_ahead_id == 'first', 'third-car following context did not update')
    checks.append('front success: new neighbor and suppressed overlapping attempt')
    rear = run_field_example((0, .8, 1.05), (0, 0, -4), success=True)
    _require(tuple(car.car_id for car in rear.ending_classification.ordered_cars) == ('first', 'third', 'second'), 'rear pass went through leading car')
    checks.append('rear success: catching does not permit a second pass')
    caught = run_field_example((0, 1, 4), (0, -5, -10), success=True)
    _require(tuple(car.car_id for car in caught.ending_classification.ordered_cars) == ('first', 'second', 'third'), 'out-of-range car silently passed')
    _require(not any(selected.applied_to_classification for selected in caught.passing_outcomes), 'out-of-range attempt was applied')
    checks.append('out-of-range catching: no automatic overtake')
    probabilities = {name: evaluate_probability(track, game_team_config().passing).probability for name, track in PROFILES}
    _require(probabilities['Attacker-friendly'] > probabilities['Balanced'] > probabilities['Defender-friendly'], 'track-profile direction reversed')
    checks.append('profile sensitivity: attacker-friendly > balanced > defender-friendly')
    return tuple(checks)


def validate_phase_five_completion() -> PhaseFiveValidationReport:
    base = game_team_config()
    cases = [
        ('balanced-green', replace(base, race_control_events=())),
        ('balanced-vsc-hidden-commitments', base),
        ('balanced-sc-visible-commitments', replace(base, pit_reaction_time_seconds=0,
            race_control_events=(RaceControlEvent(4, RaceControlState.SAFETY_CAR, 1),))),
        ('defender-friendly-vsc', replace(base, track_interactions=TrackInteractionParameters.defender_friendly())),
    ]
    for alpha, name in ((0, 'push-tradeoff'), (2, 'conserve-tradeoff')):
        cases.append((name, replace(base, race_laps=2, race_control_events=(),
            rules=RaceRules(minimum_distinct_dry_compounds=1, maximum_stops=0),
            compound_models=tuple(CompoundModel(model.compound, 0, alpha, 0) for model in base.compound_models),
            track_interactions=TrackInteractionParameters.disabled(), background_traffic=BackgroundTrafficParameters(),
            passing=PassingParameters())))
    cases.append(('61-lap-default-regression', get_full_race_scenario('singapore-2019-full-race').config))
    summaries = []
    for name, config in cases:
        first = run_game_teams(config=config)
        _, environment, teams, result = first
        actions, branches, assumptions, modes = audit_team_race(config, environment, teams, result)
        repeated = run_game_teams(config=config)
        _require(result == repeated[3], f'{name}: fresh teams did not replay exactly')
        _require(tuple(team.payoff_history for team in teams) == tuple(team.payoff_history for team in repeated[2]),
                 f'{name}: payoff tables did not replay exactly')
        if name in ('push-tradeoff', 'conserve-tradeoff'):
            expected = DriverPaceMode.PUSH if name == 'push-tradeoff' else DriverPaceMode.CONSERVE
            _require(teams[0].payoff_history[0].selected_action.mode is expected, f'{name}: wrong pace tradeoff')
        classification = result.environment_result.final_classification
        summaries.append(PhaseFiveScenarioResult(name, config.race_laps, 6 * config.race_laps, actions, branches, assumptions,
            tuple(car.car_id for car in classification.ordered_cars), tuple(car.gap_to_leader for car in classification.ordered_cars),
            modes, True, True, True))
    return PhaseFiveValidationReport(tuple(summaries), _physics_checks())


def format_phase_five_completion(report: PhaseFiveValidationReport) -> str:
    lines = ['PHASE 5.12 COMPLETION GATE: PASS', f'Objective: {report.objective}',
             'Pace beliefs: Normal; private pace and sequential visible/estimated pit commitments.',
             'Finite forecast horizon; this gate does not claim a Nash equilibrium or calibrated telemetry.']
    for case in report.scenarios:
        lines.append(f'PASS {case.name}: {case.laps} laps, {case.team_decisions} team decisions, '
                     f'{case.evaluated_actions} alternatives, {case.chance_branches} chance branches; '
                     f'hidden prior assumptions={case.hidden_prior_assumptions}; exact replay + fresh teams verified.')
        lines.append(f'  Order {" -> ".join(case.final_order)}; leader gaps '
                     f'{", ".join(f"{gap:.3f}s" for gap in case.final_gaps)}; selected paces {", ".join(case.selected_paces)}')
    lines.extend('PASS physics: ' + check for check in report.physics_checks)
    return '\n'.join(lines)


if __name__ == '__main__':
    print(format_phase_five_completion(validate_phase_five_completion()))
