"""Render the saved Phase 6.6 ledger as a concise human-readable report."""
import json
from pathlib import Path


def finalize(directory='reports/phase6_6'):
    from full_race.evaluation_report import load_batch_evidence,format_detailed_race
    directory=Path(directory)
    gate=json.loads((directory/'gate.json').read_text())
    matrix=json.loads((directory/'coverage_matrix.json').read_text())
    audits=json.loads((directory/'saved_evidence_audit.json').read_text())
    required={'GREEN','VSC_early','VSC_middle','VSC_late','SAFETY_CAR_early',
              'SAFETY_CAR_middle','SAFETY_CAR_late','multiple','SC_to_finish','VSC_to_finish',
              'feasibility','stochastic','robustness','counterfactual'}
    checked={item['scenario'] for item in audits if not item['errors']}
    errors=[]
    if checked!=required:
        errors.append(f'missing/failed saved audits: {sorted(required-checked)}')
    if not matrix['passed'] or not all(row['passed'] for row in matrix['rows']):
        errors.append('invariant matrix failed')
    for name,scenario in gate['scenarios'].items():
        if scenario['failures'] or scenario['audit_errors']:
            errors.append(f'{name} has failures')
    observed={key:sum(scenario['coverage']['counts'].get(key,0) for scenario in gate['scenarios'].values())
              for key in ('successful_passes','failed_passes','dirty_air_car_laps','clean_air_car_laps',
                          'warmup_car_laps','traffic_encounters_resolved','retirements',
                          'pace_Conserve','pace_Normal','pace_Push','VSC_starts','SAFETY_CAR_starts')}
    if any(value==0 for value in observed.values()):
        errors.append('a required integrated dynamic had zero observed exposure')
    gate['tests']=dict(count=matrix['tests_run'],passed=matrix['passed'],matrix_rows=len(matrix['rows']))
    gate['saved_evidence_audit']=dict(races=sum(item['races'] for item in audits),errors=errors)
    gate['integrated_dynamic_exposures']=observed
    if errors:
        gate['status']='INCOMPLETE'
    # Pick a sample with actual successful passing as well as controlled laps.
    multiple=load_batch_evidence(directory/'multiple/races.json.gz')
    sample=max(multiple.races,key=lambda race:(
        sum(selected.applied_to_classification and selected.branch.value=='PASS'
            for lap in race.lap_history for selected in lap.passing_outcomes),
        sum(car.record.time_breakdown.background_traffic_loss>0 for lap in race.lap_history for car in lap.car_results)))
    (directory/'sample_race_lap_by_lap.md').write_text(format_detailed_race(sample))
    gate['printed_sample']=dict(seed=sample.seed,assignment=sample.assignment,laps=len(sample.lap_history))
    diagnosis=gate['diagnosis']
    stochastic=load_batch_evidence(directory/'stochastic/races.json.gz')
    original=next(race for race in stochastic.races if race.seed==diagnosis['seed']
                  and tuple(race.assignment)==tuple(diagnosis['assignment']))
    mismatches=[]
    for lap in original.lap_history:
        rivals={car.car_id:car.record.action.mode.value for car in lap.car_results if car.car_id!=diagnosis['car_id']}
        if any(mode!='Normal' for mode in rivals.values()):
            mismatches.append(dict(lap=lap.completed_lap,assumed='Normal',realized=rivals))
    diagnosis['observed_rival_pace_mismatches']=mismatches
    diagnosis['interpretation']='Declared forecasts are internally minimized, but opponent pace beliefs often differ from realized choices. '
    diagnosis['interpretation']+='The counterfactual demonstrates policy regret in this race; it does not uniquely attribute causation or prove a general ranking.'
    (directory/'decision_diagnosis.json').write_text(json.dumps(diagnosis,indent=2)+'\n')
    (directory/'gate.json').write_text(json.dumps(gate,indent=2)+'\n')
    return gate


def render(directory='reports/phase6_6'):
    directory=Path(directory)
    gate=json.loads((directory/'gate.json').read_text())
    lines=['# Phase 6.6 results', '', f'Status: {gate["status"]}',
           f'Forecast model: {gate["forecast"]}',
           '61 scheduled laps per race; identical nominal cars and starting-tyre selection rules.', '',
           '| Scenario | Completed | Failures | VSC starts | SC starts | Pass / failed battle | Dirty-air car-laps | DNFs |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,scenario in gate['scenarios'].items():
        c=scenario['coverage']['counts']
        lines.append(f'| {name} | {c.get("completed_races",0)} | {scenario["failures"]} | '
                     f'{c.get("VSC_starts",0)} | {c.get("SAFETY_CAR_starts",0)} | '
                     f'{c.get("successful_passes",0)} / {c.get("failed_passes",0)} | '
                     f'{c.get("dirty_air_car_laps",0)} | {c.get("retirements",0)} |')
    lines+=['', 'Event counts repeat each exogenous timeline across assignment rotations. '
            'They are observed coverage counts, not independent event-rate estimates.', '',
            '## Stochastic controller comparison', '',
            '| Controller | Starts | Position counts | Win rate (95% seed-cluster CI) | Mean position | Mean finisher gap s |',
            '|---|---:|---|---|---:|---:|']
    if 'stochastic' in gate['scenarios']:
        scenario=gate['scenarios']['stochastic']
        for kind,item in scenario['controllers'].items():
            interval=item['win_rate_95ci']
            ci='n/a' if interval is None else f'{interval[0]:.1%}–{interval[1]:.1%}'
            gap=item['finisher_gap']['mean']
            lines.append(f'| {kind} | {item["starts"]} | {item["position_counts"]} | '
                         f'{item["win_rate"]:.1%} ({ci}) | {item["position"]["mean"]:.3f} | {gap:.3f} |')
        lines+=['',f'Inference uses {scenario["inference_seed_groups"]} complete seed groups; '
                'all six rotations stay together. Twelve primary seeds and four robustness seeds '
                'are exploratory budgets, not a precision guarantee. See statistics.json for '
                'conditional time/gap quantiles, sample variance and paired position intervals.']
    diagnosis=gate.get('diagnosis',{})
    if 'actual_position' in diagnosis:
        lines+=['', '## Decision diagnostic', '',
                f'Seed {diagnosis["seed"]}, car {diagnosis["car_id"]}: game actual P{diagnosis["actual_position"]}; '
                f'closed-loop fixed-plan replacement P{diagnosis.get("counterfactual_position","unavailable")}.',
                diagnosis['rule'], diagnosis['assumptions'],
                'The saved per-lap alternatives show what was predicted and chosen. '
                'This single policy replacement is diagnostic and does not establish a unique cause of underperformance.']
    lines+=['', '## Evidence', '',
            '- [Complete sample race, every lap](sample_race_lap_by_lap.md)',
            '- [Invariant coverage and executed tests](coverage_matrix.json)',
            '- [All scenario statistics and gate status](gate.json)',
            '- [Preparation/decision/replay runtime and peak memory](runtime_profile.json)',
            '- [Saved-evidence re-audit](saved_evidence_audit.json)',
            '- [Game payoff traces and counterfactual](decision_diagnosis.json)',
            '', 'Scripted schedules are hidden from teams; their scripted forecasting approximation '
            'is retained. Actual physics uses full dynamics; new Markov-event forecasts use one '
            'lap before a deterministic GREEN tail. Full-horizon Markov forecasting remains '
            'available but exceeded the initial runtime budget. No claim of universal strategy '
            'superiority, exhaustive continuous-state coverage or empirical parameter calibration.']
    (directory/'summary.md').write_text('\n'.join(lines)+'\n')
    return '\n'.join(lines)


if __name__=='__main__':
    import sys
    finalize()
    print(render())
    if '--print-sample' in sys.argv:
        print(Path('reports/phase6_6/sample_race_lap_by_lap.md').read_text())
