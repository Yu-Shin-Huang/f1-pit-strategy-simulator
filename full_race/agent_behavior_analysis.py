"""Phase 7.7: read-only seed-0 performance and behavior audit; never dispatch agents."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import csv
import hashlib
import json
import math
from pathlib import Path
import socket
import statistics
import subprocess
from unittest.mock import patch

from full_race.agent_contract import validate_request
from full_race.agent_payoffs import validate_table
from full_race.evaluation_report import load_batch_evidence, audit_race
from full_race.models import Pit

CONDITIONS = ('unassisted', 'assisted')


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def write_csv(path, rows):
    if not rows:
        path.write_text(''); return
    with path.open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key:json.dumps(value) if isinstance(value,(dict,list,tuple)) else value
                             for key,value in row.items()})


def performance_by_grid(rows):
    """Keep matchup/condition separate; report an equally weighted grid mean."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row['condition'],row['matchup'],row['controller'])].append(row)
    result = []
    for (condition,matchup,controller), values in sorted(groups.items()):
        grid = {position:[row for row in values if row['grid']==position] for position in (1,2,3)}
        if any(not group for group in grid.values()):
            raise ValueError('all grid slots are required for a grid-balanced mean')
        means = {position:statistics.mean(row['position'] for row in group) for position,group in grid.items()}
        result.append(dict(condition=condition,matchup=matchup,controller=controller,
            races=len(values),p1_n=len(grid[1]),p2_n=len(grid[2]),p3_n=len(grid[3]),
            p1_mean_finish=means[1],p2_mean_finish=means[2],p3_mean_finish=means[3],
            overall_grid_balanced_mean=statistics.mean(means.values()),
            pooled_mean_finish=statistics.mean(row['position'] for row in values),
            wins=sum(row['win'] for row in values),dnfs=sum(row['retired'] for row in values),
            mean_gap_seconds=statistics.mean(row['gap_seconds'] for row in values),
            mean_elapsed_seconds=statistics.mean(row['elapsed_seconds'] for row in values)))
    return result


def time_components(car, initial_offset):
    totals = Counter()
    for lap in car.lap_history:
        values = asdict(lap.time_breakdown)
        values['close_range_time_gain'] *= -1
        totals.update(values)
        totals['pit_loss'] += lap.pit_loss
        totals['gap_compression_gain'] -= lap.gap_compression_gain
    totals['initial_grid_offset'] = initial_offset
    if not math.isclose(sum(totals.values()),car.total_time,abs_tol=1e-6):
        raise ValueError('time decomposition does not reconcile with elapsed time')
    return dict(totals)


def stints(history):
    """Pit lap uses the OLD tyre; a new stint starts on the following lap."""
    result = []
    for lap in history:
        if not result or result[-1]['set_id'] != lap.tire_set_id:
            result.append(dict(set_id=lap.tire_set_id,compound=lap.compound.value,
                first_lap=lap.lap,last_lap=lap.lap,laps=0,degradation_seconds=0.))
        stint=result[-1]; stint['last_lap']=lap.lap; stint['laps']+=1
        stint['degradation_seconds']+=lap.time_breakdown.degradation_loss
    return result


def expected_visible(observation, car_id):
    active=[car for car in observation['classification']['ordered_cars'] if not car['retired']]
    own=next(car for car in active if car['car_id']==car_id)
    return [car['car_id'] for car in active if car['position']<own['position'] and
        own['gap_to_leader']-car['gap_to_leader']+1e-9>=observation['pit_reaction_time_seconds']]


def selected_label(row):
    if row['stage']=='PACE': return row['action']['mode']
    destination=row['action']['destination_set_id']
    own=row['request']['observation']['own']
    prefix='Stay' if destination is None else 'Pit:'+next(tire['compound'] for tire in
        own['remaining_tire_sets'] if tire['set_id']==destination)
    return prefix+'/'+row['request']['observation']['committed_own_pace']


def forecast_dominance(table, team_id, stage, selected):
    """Ex-post diagnostic only. No probability over rival actions, no Nash solution.

    PACE compares modes conditional on EACH same own pit choice and rival tuple.
    PIT compares destinations conditional on EACH same rival tuple. A flag needs
    complete, feasible numeric coverage and weak improvement in all contexts,
    with strict improvement in at least one. Objectives are lexicographic.
    """
    own_index=table['cars'].index(team_id)
    groups=defaultdict(dict)
    for actions,positions,times,feasible in table['rows']:
        own=actions[own_index]; prefix,mode=own.rsplit('/',1)
        key=tuple(action for index,action in enumerate(actions) if index!=own_index)
        if stage=='PACE': key=(prefix,)+key
        candidate=mode if stage=='PACE' else own
        groups[candidate][key]=(positions[own_index],times[own_index]) if feasible else None
    chosen=groups.get(selected,{})
    dominators=[]; comparable=0; unsupported=0
    for alternative,values in sorted(groups.items()):
        if alternative==selected: continue
        if not chosen or set(values)!=set(chosen) or any(values[key] is None or chosen[key] is None for key in chosen):
            unsupported+=1; continue
        comparable+=1; weak=True; strict=False
        for key, actual in chosen.items():
            other=values[key]
            # Values are rounded forecasts; numerical tolerance prevents float noise.
            better=(other[0]<actual[0]-1e-6 or
                    abs(other[0]-actual[0])<=1e-6 and other[1]<actual[1]-1e-6)
            equal=abs(other[0]-actual[0])<=1e-6 and abs(other[1]-actual[1])<=1e-6
            weak &= better or equal; strict |= better
        if weak and strict: dominators.append(alternative)
    return dict(selected=selected,contexts=len(chosen),comparable_alternatives=comparable,
                unsupported_alternatives=unsupported,forecast_dominators=dominators,
                flagged=bool(dominators))


def forecast_claim_conflict(row, diagnostic):
    phrases=('forecast favors this over staying','forecast favors stopping now over staying',
             'forecast favors pitting','forecast favors the stop')
    return (row['stage']=='PIT' and not row['used_fallback']
        and diagnostic['selected'].startswith('Pit:')
        and any(label.startswith('Stay/') for label in diagnostic['forecast_dominators'])
        and any(phrase in row['reason'].lower() for phrase in phrases))


def analyze(source, output):
    """Source artifacts are immutable; only analysis output is written."""
    source=Path(source); output=Path(output)
    if source.resolve()==output.resolve() or source.resolve() in output.resolve().parents:
        raise ValueError('analysis must have a separate output directory')
    output.mkdir(parents=True,exist_ok=True)
    with patch.object(socket.socket,'connect',side_effect=AssertionError('analysis network forbidden')) as network, \
         patch.object(subprocess,'Popen',side_effect=AssertionError('analysis agent dispatch forbidden')) as dispatch:
        result=_analyze(source,output)
        assert network.call_count==dispatch.call_count==0
    return result


def _analyze(source, output):
    source_status=json.loads((source/'status.json').read_text())
    if source_status['status']!='COMPLETE': raise ValueError('source pilot is incomplete')
    performance=[]; components=[]; reviews=[]; timelines=[]; payoffs=[]; reasons=[]
    context=Counter(); states=Counter(); latencies=[]; source_hashes={}
    all_assignments={}; visible=Counter(); recorded_usage=Counter()
    for condition in CONDITIONS:
        assignments=[]
        for rotation in range(1,7):
            path=source/condition/f'rotation_{rotation}'/'races.json.gz'
            source_hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
            batch=load_batch_evidence(path)
            if len(batch.races)!=1 or batch.failures: raise ValueError('invalid source race')
            race=batch.races[0]
            if race.seed!=0 or race.config.race_laps!=61 or not race.replay_verified:
                raise ValueError('unexpected pilot seed/distance/replay')
            audit_race(race); assignments.append(race.assignment)
            if sorted(race.assignment)!=['fixed','game','pi_fake']: raise ValueError('unexpected matchup')
            history=dict(race.agent_histories); runtime=dict(race.agent_runtime)
            events=[dict(lap=lap.completed_lap,state=lap.car_results[0].record.race_control_state.value)
                    for lap in race.lap_history if lap.car_results[0].record.race_control_state.value!='GREEN']
            states.update(lap.car_results[0].record.race_control_state.value for lap in race.lap_history)
            for grid,(entry,kind) in enumerate(zip(race.entries,race.assignment),1):
                car=race.result.environment_result.for_car(entry.car_id)
                finish=race.result.environment_result.final_classification.for_car(entry.car_id)
                identity=dict(condition=condition,rotation=rotation,matchup='Pi/game/fixed',
                              controller='pi' if kind=='pi_fake' else kind,grid=grid,car_id=entry.car_id)
                performance.append(dict(**identity,position=finish.position,win=finish.position==1 and not car.retired,
                    retired=car.retired,gap_seconds=finish.gap_to_leader,elapsed_seconds=car.total_time,
                    starting_set=dict(race.starting_tires)[entry.car_id].set_id,
                    pit_laps=[lap.lap for lap in car.lap_history if isinstance(lap.action,Pit)],
                    stops=[dict(lap=lap.lap,race_control=lap.race_control_state.value,pit_loss=lap.pit_loss)
                           for lap in car.lap_history if isinstance(lap.action,Pit)],
                    pace_counts=dict(Counter(lap.action.mode.value for lap in car.lap_history))))
                breakdown=time_components(car,entry.initial_time_offset)
                components.append(dict(**identity,**breakdown,elapsed_seconds=car.total_time))
                if kind!='pi_fake': continue
                rows=history[entry.car_id]; start=rows[0]
                plan=next(row['request']['context']['private_plan'] for row in rows[1:])
                latencies.extend(runtime[entry.car_id]['latencies_seconds'])
                pit_rows={row['lap']:row for row in rows if row['stage']=='PIT'}
                pace_rows={row['lap']:row for row in rows if row['stage']=='PACE'}
                pits=[]
                for row in rows:
                    request=row['request']; validate_request(request)
                    if not row['used_fallback'] and not row['transport_attempted']: raise ValueError('missing transport attempt')
                    context['decisions']+=1; context['fallbacks']+=row['used_fallback']
                    context['memory_accepted']+=row['memory_status']=='accepted'
                    if row['stage']=='START': continue
                    obs=request['observation']; context['lap_requests']+=1
                    for key in ('compound_models','race_parameters','car_performance'):
                        context[key+'_repeated']+=key in obs or key in request['context']
                    own=next(car for car in obs['classification']['ordered_cars'] if car['car_id']==entry.car_id)
                    if row['stage']=='PIT':
                        expected=expected_visible(obs,entry.car_id)
                        actual=[commit['car_id'] for commit in obs['visible_commitments']]
                        if actual!=expected: raise ValueError('pit visibility violates pairwise threshold')
                        visible['pit_requests']+=1; visible['visible_commitments']+=len(actual)
                    table=request['context']['payoff_forecasts']
                    if table is not None:
                        validate_table(table,request)
                        diagnostic=forecast_dominance(table,entry.car_id,row['stage'],selected_label(row))
                        conflict=forecast_claim_conflict(row,diagnostic)
                        payoffs.append(dict(reason=row['reason'],explanation_conflict=conflict,condition=condition,rotation=rotation,lap=row['lap'],stage=row['stage'],
                            fallback=row['used_fallback'],**diagnostic))
                    reasons.append(dict(condition=condition,rotation=rotation,lap=row['lap'],stage=row['stage'],
                        position=own['position'],reason=row['reason'],fallback=row['used_fallback'],error=row['error'],
                        mentions_forecast=any(word in row['reason'].lower() for word in ('forecast','payoff','table'))))
                for lap in car.lap_history:
                    pace=pace_rows[lap.lap]; pit=pit_rows[lap.lap]
                    before=race.lap_history[lap.lap-1].starting_classification.for_car(entry.car_id)
                    after=race.lap_history[lap.lap-1].ending_classification.for_car(entry.car_id)
                    destination=lap.action.set_id if isinstance(lap.action,Pit) else None
                    if destination:
                        count=len(pits)
                        window=plan['pit_windows'][count] if plan and count<len(plan['pit_windows']) else None
                        already=len(pit['request']['observation']['own']['compounds_used'])>=race.config.rules.minimum_distinct_dry_compounds
                        pits.append(dict(lap=lap.lap,from_set=lap.tire_set_id,to_set=destination,
                            wear_units=lap.effective_wear_units_at_start,physical_age=lap.tire_age_at_start,
                            race_control=lap.race_control_state.value,required_compounds_already_used=already,
                            advisory_window=window,inside_advisory_window=(window['earliest_lap']<=lap.lap<=window['latest_lap']) if window else None,
                            reason=pit['reason'],fallback=pit['used_fallback']))
                    timelines.append(dict(condition=condition,rotation=rotation,grid=grid,lap=lap.lap,
                        starting_position=before.position,ending_position=after.position,gap_to_leader_seconds=after.gap_to_leader,
                        race_control=lap.race_control_state.value,set_on_lap=lap.tire_set_id,
                        compound_on_lap=lap.compound.value,wear_units_at_start=lap.effective_wear_units_at_start,
                        pace=lap.action.mode.value,pit_destination=destination,lap_seconds=lap.total_time,
                        degradation_seconds=lap.time_breakdown.degradation_loss,pit_loss_seconds=lap.pit_loss,
                        pace_reason=pace['reason'],pit_reason=pit['reason'],
                        fallback=pace['used_fallback'] or pit['used_fallback']))
                reviews.append(dict(condition=condition,rotation=rotation,grid=grid,starting_set=start['action']['set_id'],
                    plan=plan,position=finish.position,gap_seconds=finish.gap_to_leader,events=events,pits=pits,
                    closely_spaced_stop_pairs=[(a['lap'],b['lap']) for a,b in zip(pits,pits[1:]) if b['lap']-a['lap']<=3],
                    stints=stints(car.lap_history),degradation_seconds=breakdown['degradation_loss'],
                    final_lap_degradation_seconds=car.lap_history[-1].time_breakdown.degradation_loss,
                    pace_counts=dict(Counter(lap.action.mode.value for lap in car.lap_history)),
                    fallbacks=sum(row['used_fallback'] for row in rows),
                    rejected_memory=sum(row['memory_status']=='rejected' for row in rows)))
                for _,sdk_rows in race.sdk_histories:
                    for row in sdk_rows:
                        if row['metadata']['backend']!='live': raise ValueError('fake source is not performance evidence')
                        recorded_usage.update({key:row['metadata']['usage'][key] for key in ('input','output','cacheRead','cacheWrite')})
        if len(set(assignments))!=6: raise ValueError('grid rotations are incomplete')
        all_assignments[condition]=assignments
    if all_assignments['assisted']!=all_assignments['unassisted']: raise ValueError('unmatched grid rotations')
    budget=json.loads((source/'budget.json').read_text())
    charge=(recorded_usage['input']*.10+recorded_usage['output']*.50+recorded_usage['cacheRead']*.01+recorded_usage['cacheWrite']*.125)/1e6
    if not math.isclose(charge,budget['charged_usd'],abs_tol=1e-9): raise ValueError('cost reconciliation failed')
    summary=performance_by_grid(performance)
    paired=[]
    for rotation in range(1,7):
        a=next(row for row in reviews if row['condition']=='unassisted' and row['rotation']==rotation)
        b=next(row for row in reviews if row['condition']=='assisted' and row['rotation']==rotation)
        paired.append(dict(rotation=rotation,pi_grid=a['grid'],unassisted_gap=a['gap_seconds'],assisted_gap=b['gap_seconds'],
                           assisted_minus_unassisted_gap=b['gap_seconds']-a['gap_seconds'],
                           unassisted_pits=[x['lap'] for x in a['pits']],assisted_pits=[x['lap'] for x in b['pits']]))
    output_data=dict(status='PASS_SEED0_DESCRIPTIVE_AUDIT',seeds=[0],races=12,independent_seed_groups=1,
        api_requests_during_analysis=0,api_cost_during_analysis_usd=0,
        historical_api_token_cost_usd=charge,source_hashes=source_hashes,
        performance=summary,controller_races=performance,paired_pi_conditions=paired,information_audit=dict(context),visibility_audit=dict(visible),
        race_control_shared_laps=dict(states),usage=dict(recorded_usage),
        sdk_latency_seconds=dict(n=len(latencies),mean=statistics.mean(latencies),median=statistics.median(latencies),
            p95=sorted(latencies)[math.ceil(.95*len(latencies))-1]),
        payoff_diagnostics=dict(decisions_with_table=len(payoffs),flags=sum(x['flagged'] and not x['fallback'] for x in payoffs),
            explanation_conflicts=sum(x['explanation_conflict'] for x in payoffs),
            note='Conditional robust dominance under rounded approximate forecasts, not Nash, policy optimality or hindsight proof.'),
        next_experiment=dict(status='NOT_SELECTED_NOT_AUTHORIZED',seed_count=None,
            prerequisites=['Review public static-model retention, compact memory and response formatting.',
                'Make only agreed fixes; validate with free fixtures and replay checks.',
                'Freeze prompts, controller version, matchup and metrics before final collection.',
                'Select seed count after this audit; re-estimate cost and obtain fresh paid permission.']))
    write_json(output/'analysis.json',output_data)
    write_json(output/'race_reviews.json',reviews); write_json(output/'payoff_audit.json',payoffs)
    write_json(output/'reason_audit.json',reasons)
    write_csv(output/'car_race_results.csv',performance)
    write_csv(output/'performance.csv',summary); write_csv(output/'time_components.csv',components)
    write_csv(output/'pi_lap_timeline.csv',timelines); write_csv(output/'paired_conditions.csv',paired)
    _write_report(output,output_data,reviews,components,payoffs,reasons,timelines)
    return output_data


def _write_report(output,data,reviews,components,payoffs,reasons,timelines):
    lines=['# Phase 7.7 — seed-0 performance and behavior audit','',
        'This analysis reads the 12 completed live races. No agents, API calls, new simulations or installations were used. Analysis API cost: $0.',
        '', '## Performance by starting grid and overall', '',
        'Each table is one opponent combination and assistance condition. Every controller has two starts per grid slot. Overall is the equal-weight mean of the three grid means.',
        'Rows describe results inside that matchup; they do not isolate controller strength against identical opponents. Pi faces game + fixed; game faces Pi + fixed.',
        'Both Pi conditions face the same opponent controller types. Their realized decisions and race trajectories can differ.', '']
    for condition in CONDITIONS:
        lines += ['',f'### Pi/game/fixed — {condition}', '',
            '| Controller | P1 avg finish | P2 avg finish | P3 avg finish | Overall | Wins / races | Mean gap (s) | Mean elapsed (s) |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
        for row in data['performance']:
            if row['condition']==condition:
                lines.append(f'| {row["controller"]} | {row["p1_mean_finish"]:.3f} | {row["p2_mean_finish"]:.3f} | {row["p3_mean_finish"]:.3f} | {row["overall_grid_balanced_mean"]:.3f} | {row["wins"]} / {row["races"]} | {row["mean_gap_seconds"]:.3f} | {row["mean_elapsed_seconds"]:.3f} |')
    paired=data['paired_pi_conditions']; improvement=-statistics.mean(x['assisted_minus_unassisted_gap'] for x in paired)
    lines += ['', f'Pi’s mean gap is {improvement:.3f} s smaller with assistance, but every Pi finish is still P3. This is a descriptive one-seed contrast, not a causal or population-level estimate. No confidence interval treating rotations as independent seeds is reported. API response randomness was not controlled, and private pre-race plans can differ between conditions; fresh model calls are not deterministic replays.',
        '', '## Where the elapsed time went', '',
        'These are observed signed time components, not isolated causal effects. Pit laps use the old tyre; the destination tyre starts next lap. Initial grid offsets are included in elapsed time. All component sums reconcile to recorded elapsed time.', '',
        '| Condition | Controller | Degradation (s) | Pit loss (s) | Pace adjustment (s) | Dirty air (s) | Background traffic (s) |',
        '|---|---|---:|---:|---:|---:|---:|']
    for condition in CONDITIONS:
        for kind in ('game','fixed','pi'):
            rows=[row for row in components if row['condition']==condition and row['controller']==kind]
            vals=[statistics.mean(row[key] for row in rows) for key in ('degradation_loss','pit_loss','driver_mode_adjustment','dirty_air_loss','background_traffic_loss')]
            lines.append('| '+condition+' | '+kind+' | '+' | '.join(f'{value:.3f}' for value in vals)+' |')
    lines += ['', 'The full signed decomposition is in `time_components.csv`; it also includes fuel, warm-up, passing, race control, close-range gains and grid offsets.',
        '', '## Pit, tyre and pace behavior', '',
        '| Condition | Rotation | Pi grid | Pit laps | Stints (actual laps on each set) | Total degradation (s) | Final-lap degradation (s) |',
        '|---|---:|---:|---|---|---:|---:|']
    for row in reviews:
        stint_text=', '.join(f'{x["compound"]}: {x["first_lap"]}–{x["last_lap"]} ({x["laps"]})' for x in row['stints'])
        lines.append(f'| {row["condition"]} | {row["rotation"]} | {row["grid"]} | {[x["lap"] for x in row["pits"]]} | {stint_text} | {row["degradation_seconds"]:.3f} | {row["final_lap_degradation_seconds"]:.3f} |')
    lines += ['', '### Recorded starting tyres and pit schedules', '',
        '| Condition | Controller | Starting sets (counts) | Pit schedules (counts) |',
        '|---|---|---|---|']
    for condition in CONDITIONS:
        for controller in ('game','fixed'):
            values=[row for row in data['controller_races'] if row['condition']==condition and row['controller']==controller]
            starts=', '.join(f'{tire} × {count}' for tire,count in Counter(row['starting_set'] for row in values).items())
            schedules=', '.join(f'{schedule} × {count}' for schedule,count in Counter(
                '; '.join(f'lap {stop["lap"]}: {stop["race_control"]}, {stop["pit_loss"]:g} s' for stop in row['stops'])
                for row in values).items())
            lines.append(f'| {condition} | {controller} | {starts} | {schedules} |')
    lines += ['', 'These are recorded seed-0 schedules, not universal strategy rules. A VSC stop costs 13.2 s here versus 22 s in GREEN, an 8.8 s accounting difference. That is not an isolated counterfactual claim: stop timing also changes tyre use and race interactions. `car_race_results.csv` records all 36 car starts.']
    example=next(row for row in reviews if row['condition']=='unassisted' and row['rotation']==1)
    second=example['pits'][1]
    lines += ['', '### Concrete decision review: unassisted rotation 1', '',
        'Pi starts Medium, pits on lap 20 to Hard, then on lap 22 to Soft. Hard is used on laps 21–22; Soft is used on laps 23–61 (39 laps).',
        f'The lap-22 observation already lists Hard and Medium as used, so a third compound is not needed to meet the minimum-two rule. The original second-stop window was {second["advisory_window"]}; plans are advisory, so departure itself is not illegal.',
        '', '> '+second['reason'], '',
        f'The resulting final-lap degradation term is {example["final_lap_degradation_seconds"]:.5f} s. This is an observed consequence of the actual long stint; it does not establish the exact result of an unplayed alternative.',
        '', 'Race-control coverage is '+str(data['race_control_shared_laps'])+'. There is no SC in this dataset. DNF risk is disabled in these source races. Do not claim SC or DNF adaptation was evaluated.',
        '', '## Payoff-table audit', '',
        f'{len(payoffs)} lap decisions received validated tables. {data["payoff_diagnostics"]["flags"]} accepted decisions have a conditionally dominating alternative under the displayed forecasts.',
        'For PIT, comparison holds every rival pit tuple fixed. For PACE, it also holds each possible own pit choice fixed, because the pit decision has not yet been made. Null/infeasible or incomplete contexts are not scored as zero and cannot establish dominance.',
        'This diagnostic assigns no rival-action probabilities and computes no Nash equilibrium. Forecasts use approximate rival wear/Normal pace and optimized individual continuations, not the actual Pi future policy or a full battle rollout. A forecast discrepancy alone does not prove an irrational decision.',
        f'{sum(row["mentions_forecast"] for row in reasons if row["condition"]=="assisted")} assisted explanations mention forecasts/tables/payoffs. Mentions do not establish internal reasoning or correct use. See `payoff_audit.json` and `reason_audit.json` for reproducible flags and original short explanations.',
        '', '### Explanation/forecast consistency', '',
        f'{sum(row["explanation_conflict"] for row in payoffs)} explanations explicitly say "forecast favors" a stop although staying conditionally dominates that stop in the table. These are narrow, reproducible explanation flags, not a full automatic assessment of reasoning.',
        'A concrete example is assisted rotation 4, lap 5: Pi says "Pit now onto the required second compound while the stop is cheap; forecast favors this over staying, and Hard supports a long stint before a later Soft stop." The observed control state is GREEN, with a 22 s pit loss.',
        'Holding both rivals at Stay/Normal, staying and pitting Hard both forecast P3; expected total time is 6562.963 s for Stay/Normal versus 6582.589 s for Pit:Hard/Normal. Staying also dominates across the other comparable rival tuples. No hidden opponent decisions were supplied to Pi for this check.',
        '', '## Information, memory and reliability', '',
        '- Public compound curves, pace/wear effects and other race parameters are supplied at START, not repeated in fresh PACE/PIT requests. The pre-race plan persists, but does not retain all numerical model constants.',
        f'- Accepted memory updates: {data["information_audit"]["memory_accepted"]}. This is unused optional memory, not rejected memory or evidence of cross-team leakage.',
        f'- All {data["visibility_audit"]["pit_requests"]} PIT requests satisfy pairwise visibility at the 2-second threshold. Stage schemas exclude private rival wear/pace. Only permitted commitments are visible.',
        f'- Fallbacks: {data["information_audit"]["fallbacks"]}/{data["information_audit"]["decisions"]}. The malformed assisted rotation-1 lap-8 PIT response included prose before JSON. It was charged once and fell back without a paid retry.',
        f'- Historical API token cost: ${data["historical_api_token_cost_usd"]:.7f}. Analysis cost: $0. Mean/median/p95 SDK call latency: {data["sdk_latency_seconds"]["mean"]:.3f}/{data["sdk_latency_seconds"]["median"]:.3f}/{data["sdk_latency_seconds"]["p95"]:.3f} s.',
        '', '## Recommended next work — not executed', '',
        '1. Agree on retaining a bounded public static model brief in every fresh decision context. Keep rival private state and future draws hidden.',
        '2. Agree on compact history/plan-progress retention and stricter JSON output enforcement. Do not force a strategy or deliberately weaken opponents.',
        '3. Validate any approved changes offline, freeze the controller and prompts, and keep this seed-0 pilot as development evidence.',
        '4. Then select the final matchup(s) and number of independent seeds. If ranking candidate controllers, use common opponents and matched grids/seeds. Present a new cost estimate and obtain permission before paid validation or collection.',
        '', 'No final seed count is selected here. One seed supports diagnosis, not an estimate of between-seed uncertainty. Named personalities and all-Pi lineups were not tested live in this dataset.',
        '', '## Evidence', '', '`analysis.json`, `performance.csv`, `paired_conditions.csv`, `time_components.csv`, `race_reviews.json`, `payoff_audit.json`, `reason_audit.json`, and `pi_lap_timeline.csv`. Source compressed-evidence SHA256 hashes are stored in `analysis.json`.']
    (output/'summary.md').write_text('\n'.join(lines)+'\n')
    detail=output/'races'; detail.mkdir(exist_ok=True)
    for review in reviews:
        rows=[row for row in timelines if row['condition']==review['condition'] and row['rotation']==review['rotation']]
        text=[f'# {review["condition"]} rotation {review["rotation"]} — Pi from P{review["grid"]}', '',
              '| Lap | RC | Tyre used | Wear units | Pace | Pit to | Finish pos | Gap (s) | Lap (s) | Degradation (s) |',
              '|---:|---|---|---:|---|---|---:|---:|---:|---:|']
        for row in rows:
            text.append(f'| {row["lap"]} | {row["race_control"]} | {row["set_on_lap"]} | {row["wear_units_at_start"]} | {row["pace"]} | {row["pit_destination"] or "—"} | {row["ending_position"]} | {row["gap_to_leader_seconds"]:.3f} | {row["lap_seconds"]:.3f} | {row["degradation_seconds"]:.3f} |')
        text+=['', '## Pit explanations', '']
        for pit in review['pits']:
            text += [f'Lap {pit["lap"]}: {pit["from_set"]} → {pit["to_set"]}; compounds already sufficient: {pit["required_compounds_already_used"]}; inside original advisory window: {pit["inside_advisory_window"]}.','', '> '+pit['reason'], '']
        (detail/f'{review["condition"]}_rotation_{review["rotation"]}.md').write_text('\n'.join(text)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',default='reports/phase7_6_live')
    parser.add_argument('--output',default='reports/phase7_7')
    args=parser.parse_args(); result=analyze(args.source,args.output)
    print(json.dumps({key:result[key] for key in ('status','races','independent_seed_groups','api_requests_during_analysis','payoff_diagnostics')},indent=2))

if __name__=='__main__': main()
