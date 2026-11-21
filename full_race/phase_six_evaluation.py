"""Executable full-distance Phase 6.6 gate and saved lap-by-lap evidence."""
from dataclasses import replace
import io
import json
from pathlib import Path
import time
import unittest

from full_race.evaluation_report import (audit_race, batch_statistics, observed_coverage,
                                         format_detailed_race, save_batch_evidence, json_evidence)
from full_race.monte_carlo import default_experiment, run_batch, format_batch
from full_race.models import (RaceControlEvent, RaceControlState, RaceControlMode,
                              standard_pace_mode_models)
from full_race.scenarios import SINGAPORE_2019_FULL_RACE
from full_race.retirement import RetirementRisk
from full_race.uncertainty import PhysicsUncertaintyParameters


def full_distance_experiment(seeds=(42,)):
    template = default_experiment(seeds,61)
    historical = SINGAPORE_2019_FULL_RACE.config
    # Retain the project's documented full-distance tyre/pit/fuel model rather
    # than extrapolating eight-lap demonstration degradation to an entire GP.
    config = replace(template.config, race_name='Integrated 61-lap evaluation (synthetic enabled dynamics)',
                     track_base_time=historical.track_base_time, pit_loss=historical.pit_loss,
                     lap_1_fuel_time_loss=historical.lap_1_fuel_time_loss,
                     compound_models=historical.compound_models,
                     pace_mode_models=standard_pace_mode_models(), markov_forecast_laps=1)
    return replace(template,config=config)


def scenario_experiments():
    base = full_distance_experiment()
    recipes = [('GREEN',())]
    for state in (RaceControlState.VSC,RaceControlState.SAFETY_CAR):
        for name,lap in (('early',5),('middle',30),('late',55)):
            recipes.append((f'{state.value}_{name}',(RaceControlEvent(lap,state,2 if state is RaceControlState.VSC else 3),)))
    recipes += [
        ('multiple',(RaceControlEvent(12,RaceControlState.VSC,2),
                     RaceControlEvent(32,RaceControlState.SAFETY_CAR,3),
                     RaceControlEvent(55,RaceControlState.VSC,1))),
        ('SC_to_finish',(RaceControlEvent(58,RaceControlState.SAFETY_CAR,4),)),
        ('VSC_to_finish',(RaceControlEvent(60,RaceControlState.VSC,2),)),
    ]
    return tuple((name,replace(base,config=replace(base.config,
                 race_control_mode=RaceControlMode.SCRIPTED,race_control_events=events))) for name,events in recipes)


MATRIX_MODULES = {
    'clean-air pace / physical age / effective wear / compound degradation / pace modes': ('physics','transitions','models'),
    'dirty air / extra wear / following and proximity thresholds': ('interactions','field_interactions'),
    'passing score / eligibility / stochastic and deterministic outcomes': ('passing','passing_sensitivity'),
    'post-pass timing / next-lap counterpass': ('successful_pass',),
    'both-car failed-battle loss / blocking / third-car benefit': ('failed_pass','field_interactions'),
    'pit timing / inventory / warm-up / compound legality': ('environment','terminal','plan_execution'),
    'background traffic / explicit dirty-air combination / controlled outlap': ('background_traffic',),
    'VSC / SC durations / restart / pit loss / compression': ('race_control','event_distributions','race_control_validation'),
    'retirement / frozen state / no later decisions / reduced fields': ('retirement',),
    'private sampled physics / nominal forecasts / disabled equivalence': ('uncertainty',),
    'team information / pace and pit protocol / minimum payoff': ('game_team','controller_runner','phase_five_validation'),
    'seed replay / stream independence / batch rotations / statistics': ('seeding','passing_report','monte_carlo','evaluation'),
}


def run_test_matrix(directory):
    suite = unittest.defaultTestLoader.discover('tests')
    def identifiers(node):
        if isinstance(node,unittest.TestSuite):
            return [name for child in node for name in identifiers(child)]
        return [node.id()]
    names = identifiers(suite)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    (directory/'regression_tests.txt').write_text(stream.getvalue())
    bad = {test.id() for test,_ in result.failures+result.errors+result.skipped}
    rows = []
    for feature, modules in MATRIX_MODULES.items():
        selected = [name for name in names if any(f'test_full_race_{module}.' in name for module in modules)]
        rows.append(dict(feature=feature,scope='deterministic boundary/unit and short integration checks',
                         passed=bool(selected) and not any(name in bad for name in selected),
                         tests=selected,failures=[name for name in selected if name in bad]))
    report = dict(tests_run=result.testsRun,passed=result.wasSuccessful(),rows=rows,
                  note='Unit checks prove named invariants; full-distance observed coverage is reported separately.')
    (directory/'coverage_matrix.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def diagnose_game_race(batch, directory):
    """One explicit closed-loop fixed-plan counterfactual; no hidden oracle."""
    successful = [race for race in batch.races if not race.error and 'game' in race.assignment]
    if not successful:
        return {'status':'unavailable'}
    def game_position(race):
        entry = race.entries[race.assignment.index('game')]
        return race.result.environment_result.final_classification.for_car(entry.car_id).position
    selected = max(successful,key=game_position)
    index = selected.assignment.index('game')
    car_id = selected.entries[index].car_id
    alternative = tuple('fixed' if kind=='game' else kind for kind in selected.assignment)
    experiment = replace(batch.experiment,seeds=(selected.seed,),assignments=(alternative,))
    counterfactual = run_batch(experiment)
    save_batch_evidence(counterfactual,directory/'counterfactual')
    traces = []
    for identity,analyses in selected.payoff_histories:
        if identity!=car_id:
            continue
        for analysis in analyses:
            if analysis.stage!='PACE':
                continue
            actual = selected.lap_history[analysis.lap-1].for_car(car_id).record
            traces.append(dict(lap=analysis.lap,selected=repr(analysis.selected_action),
                actual_action=repr(actual.action),rival_pace_belief=analysis.opponent_pace_belief.value,
                alternatives=[dict(action=repr(item.action),position=item.outcome.position_for(car_id),
                                   time=item.outcome.time_for(car_id)) for item in analysis.evaluations],
                actual_lap_time=actual.total_time))
    original_car = selected.result.environment_result.for_car(car_id)
    report = dict(seed=selected.seed,assignment=selected.assignment,car_id=car_id,
                  actual_position=game_position(selected),actual_time=original_car.total_time,
                  counterfactual_error=counterfactual.races[0].error,traces=traces,
                  rule='Replace only game controller by fixed; fresh other controllers, same identity/exogenous seeds. '
                       'Action-dependent traffic/passing opportunities can diverge. This is not a same-draw causal oracle.',
                  assumptions='Rivals assumed Normal; current interactions plus limited future interaction correction; '
                              'new Markov event horizon=1, deterministic GREEN tail; future DNF excluded from payoff.')
    if not counterfactual.failures:
        other = counterfactual.races[0].result.environment_result
        report.update(counterfactual_position=other.final_classification.for_car(car_id).position,
                      counterfactual_time=other.for_car(car_id).total_time)
    (directory/'decision_diagnosis.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def run_evaluation(directory='reports/phase6_6', stochastic_seeds=12, robustness_seeds=4):
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    started = time.perf_counter()
    ledger = {'status':'RUNNING','scheduled_laps':61,
              'forecast':'one-lap new-event horizon; exact GREEN tyre/pace/pit tail; actual events span full race',
              'seed_count_rationale':'12 primary seed groups (~minutes after 5s pilot); 4 robustness groups. '
                                     'Finite exploratory budget, not a precision guarantee; report bootstrap intervals.',
              'scenarios':{},'failures':[]}
    def save_ledger():
        (directory/'gate.json').write_text(json.dumps(ledger,indent=2)+'\n')
    def evaluate(name,experiment):
        print(f'START {name}: {len(experiment.seeds)*len(experiment.assignments)} full-distance races',flush=True)
        batch = run_batch(experiment,progress=lambda race: print(
            f'{name} seed={race.seed} {race.assignment}: {race.error or "PASS"} {race.elapsed_seconds:.2f}s',flush=True))
        errors = []
        for race in batch.races:
            try:
                audit_race(race)
            except ValueError as error:
                errors.append(str(error))
        save_batch_evidence(batch,directory/name)
        summary = batch_statistics(batch)
        summary['audit_errors'] = errors
        ledger['scenarios'][name] = summary
        ledger['failures'].extend(f'{name}: {error}' for error in errors)
        save_ledger()
        print(format_batch(batch),flush=True)
        return batch
    save_ledger()
    pilot = evaluate('feasibility',replace(full_distance_experiment(),assignments=(('game','fixed','reactive'),)))
    if pilot.failures:
        ledger['status']='INCOMPLETE: feasibility failed'
        save_ledger()
        return ledger
    print('Running regression and invariant coverage matrix...',flush=True)
    matrix = run_test_matrix(directory)
    ledger['tests']=dict(count=matrix['tests_run'],passed=matrix['passed'],matrix_rows=len(matrix['rows']))
    if not matrix['passed'] or not all(row['passed'] for row in matrix['rows']):
        ledger['failures'].append('regression/invariant matrix failure')
    for name,experiment in scenario_experiments():
        batch = evaluate(name,experiment)
        if name=='multiple':
            successful=[race for race in batch.races if not race.error]
            sample = max(successful,key=lambda race: (
                sum(selected.applied_to_classification and selected.branch.value=='PASS'
                    for lap in race.lap_history for selected in lap.passing_outcomes),
                sum(car.record.time_breakdown.background_traffic_loss>0
                    for lap in race.lap_history for car in lap.car_results)),default=None)
            if sample:
                (directory/'sample_race_lap_by_lap.md').write_text(format_detailed_race(sample))
    stochastic = evaluate('stochastic',full_distance_experiment(tuple(range(stochastic_seeds))))
    base = full_distance_experiment(tuple(range(robustness_seeds)))
    robust = replace(base,config=replace(base.config,physics_uncertainty=PhysicsUncertaintyParameters(True)),
                     entries=tuple(replace(entry,retirement_risk=RetirementRisk(.10,'Synthetic equal robustness risk')) for entry in base.entries))
    evaluate('robustness',robust)
    ledger['diagnosis'] = diagnose_game_race(stochastic,directory)
    ledger['elapsed_seconds']=time.perf_counter()-started
    ledger['status']='PASS (finite declared scenario coverage; no superiority claim)' if not ledger['failures'] else 'INCOMPLETE'
    save_ledger()
    (directory/'README.md').write_text(
        '# Phase 6.6 evidence\n\nRead gate.json for all scenario coverage/statistics and failures. '
        'coverage_matrix.json links invariants to executed regression tests. Each scenario contains '
        'tagged JSON/gzip full race evidence, statistics.json and per-race Markdown logs. '
        'sample_race_lap_by_lap.md prints the complete multiple-neutralization race. '
        'decision_diagnosis.json and counterfactual/ retain a declared matched-seed policy replacement.\n\n'
        'All cars have equal nominal physics and starting selection rules. Scripted future schedules '
        'are not supplied to teams. Markov forecasts use a declared one-lap new-event horizon; '
        'unrestricted event forecasting timed out in the feasibility study. Physics and actions '
        'remain enabled. Statistics are grouped by seed, not by assignment repetition. '
        'Small samples, degenerate intervals and unobserved combinations remain limitations.\n')
    from verify_phase_six_evidence import main as verify_saved
    from full_race.evaluation_profile import main as profile_runtime
    from full_race.evaluation_summary import finalize,render
    profile_runtime(directory)
    verify_saved(directory)
    ledger=finalize(directory)
    render(directory)
    print(f'GATE: {ledger["status"]}; evidence={directory.resolve()}',flush=True)
    print((directory/'sample_race_lap_by_lap.md').read_text(),flush=True)
    return ledger


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='reports/phase6_6')
    parser.add_argument('--stochastic-seeds',type=int,default=12)
    parser.add_argument('--robustness-seeds',type=int,default=4)
    parser.add_argument('--tests-only',action='store_true')
    args = parser.parse_args()
    if args.tests_only:
        directory=Path(args.output)
        directory.mkdir(parents=True,exist_ok=True)
        matrix=run_test_matrix(directory)
        print(json.dumps({'tests_run':matrix['tests_run'],'passed':matrix['passed']}))
        if not matrix['passed']:
            raise SystemExit(1)
        return
    report = run_evaluation(args.output,args.stochastic_seeds,args.robustness_seeds)
    if not report['status'].startswith('PASS'):
        raise SystemExit(1)


if __name__=='__main__':
    main()
