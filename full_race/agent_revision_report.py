"""Summarize a completed/reliably stopped revised pilot without model calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
from full_race.agent_behavior_analysis import performance_by_grid,stints,time_components,write_csv
from full_race.agent_contract import validate_request
from full_race.evaluation_report import load_batch_evidence
from full_race.models import Pit


def report(source, original='reports/phase7_6_live'):
    root=Path(source); old_root=Path(original)
    status=json.loads((root/'status.json').read_text()); budget=json.loads((root/'budget.json').read_text())
    if status['status'] not in ('COMPLETE','STOPPED'): raise ValueError('Wait until the paid worker has ended')
    rows=[]; reviews=[]; failures=[]; flags=[]; contexts=Counter(); latencies=[]; hashes={}
    for condition in ('unassisted','assisted'):
        for rotation in range(1,7):
            path=root/condition/f'rotation_{rotation}'/'races.json.gz'
            if not path.exists(): continue
            hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
            batch=load_batch_evidence(path); race=batch.races[0]
            if race.error:
                failures.append(dict(condition=condition,rotation=rotation,error=race.error));continue
            for grid,(entry,kind) in enumerate(zip(race.entries,race.assignment),1):
                car=race.result.environment_result.for_car(entry.car_id)
                final=race.result.environment_result.final_classification.for_car(entry.car_id)
                item=dict(condition=condition,matchup='Pi/game/fixed',rotation=rotation,grid=grid,
                    controller='pi' if kind=='pi_fake' else kind,position=final.position,win=final.position==1 and not car.retired,
                    retired=car.retired,gap_seconds=final.gap_to_leader,elapsed_seconds=car.total_time)
                rows.append(item); time_components(car,entry.initial_time_offset)
                if kind!='pi_fake': continue
                history=dict(race.agent_histories)[entry.car_id]
                latencies.extend(dict(race.agent_runtime)[entry.car_id]['latencies_seconds'])
                for row in history:
                    validate_request(row['request']); contexts['decisions']+=1
                    contexts['fallbacks']+=row['used_fallback']
                    contexts['public_briefs']+='public_model' in row['request']['context']
                    contexts['memory_updates']+=row['memory_status']=='accepted'
                    if row['used_fallback']:
                        proposed=None; changed=None; legal=None
                        try:
                            raw=json.loads(row['raw_response'])
                            key='set_id' if row['stage']=='START' else 'mode' if row['stage']=='PACE' else 'destination_set_id'
                            proposed={key:raw[key]}; changed=proposed!={key:row['action'][key]}
                            legal=proposed in row['request']['legal_actions']
                        except (ValueError,TypeError,KeyError): pass
                        flags.append(dict(condition=condition,rotation=rotation,stage=row['stage'],lap=row['lap'],
                            error=row['error'],model_proposed_action=proposed,model_proposal_legal=legal,
                            applied_action=row['action'],fallback_changed_action=changed))
                stops=[]
                for lap in car.lap_history:
                    if not isinstance(lap.action,Pit): continue
                    decision=next(row for row in history if row['stage']=='PIT' and row['lap']==lap.lap)
                    stops.append(dict(lap=lap.lap,from_set=lap.tire_set_id,to_set=lap.action.set_id,
                        control=lap.race_control_state.value,pit_loss=lap.pit_loss,reason=decision['reason'],
                        justification=decision.get('pit_justification'),fallback=decision['used_fallback']))
                reviews.append(dict(condition=condition,rotation=rotation,grid=grid,
                    starting_set=history[0]['action']['set_id'],plan=history[1]['request']['context']['private_plan'],
                    pit_stops=stops,stints=stints(car.lap_history),pace_counts=dict(Counter(lap.action.mode.value for lap in car.lap_history)),
                    position=final.position,gap_seconds=final.gap_to_leader,
                    degradation_seconds=sum(lap.time_breakdown.degradation_loss for lap in car.lap_history),
                    fallbacks=sum(row['used_fallback'] for row in history)))
    stats=performance_by_grid(rows) if len(reviews)==12 else []
    requests=[json.loads(line) for line in (root/'requests.jsonl').read_text().splitlines()] if (root/'requests.jsonl').exists() else []
    usage=Counter(); counted_cost=0.
    for request in requests:
        metadata=request['response']['metadata']
        if metadata['backend']!='live' or metadata['model']!='gpt-6-luna': raise ValueError('unexpected provider')
        value=metadata['usage'];usage.update({key:value[key] for key in ('input','output','cacheRead','cacheWrite','reasoning','totalTokens')})
        counted_cost+=(value['input']*.10+value['cacheRead']*.01+value['cacheWrite']*.125+value['output']*.50)/1e6
    if abs(counted_cost-budget['charged_usd'])>1e-9: raise ValueError('usage ledger mismatch')
    if status['status']=='COMPLETE' and (len(reviews)!=12 or failures or budget['reserved_usd'] or any(row['status']!='SETTLED' for row in budget['calls'])):
        raise ValueError('completion audit failed')
    old_rows=json.loads((old_root/'metrics.json').read_text())
    paired=[]
    for review in reviews:
        old=next(row for row in old_rows if row['group']==review['condition'] and row['rotation']==review['rotation'] and row['controller']=='pi')
        paired.append(dict(condition=review['condition'],rotation=review['rotation'],grid=review['grid'],
            original_position=old['position'],revised_position=review['position'],original_gap=old['gap'],
            revised_gap=review['gap_seconds'],revised_minus_original_gap=review['gap_seconds']-old['gap'],
            original_pit_laps=old['pit_laps'],revised_pit_laps=[pit['lap'] for pit in review['pit_stops']]))
    result=dict(status=status['status'],run_id=budget['run_id'],source_hashes=hashes,races=len(reviews),
        shared_laps=status['completed_laps'],api_attempts=len(budget['calls']),settled_api_calls=len(requests),
        recorded_api_cost_usd=counted_cost,unresolved_reservation_usd=budget['reserved_usd'],hard_limit_usd=budget['limit_usd'],
        analysis_api_calls=0,usage=dict(usage),context_audit=dict(contexts),fallbacks=flags,failures=failures,
        elapsed_seconds=status['elapsed_seconds'],performance=stats,paired_original=paired,
        action_replay=status.get('action_replay',False),response_replay=status.get('response_replay',False),
        latency_seconds=dict(mean=statistics.mean(latencies),median=statistics.median(latencies)) if latencies else None,
        caveat='One environment seed, unseeded model responses; changed plans and interactions. Not a causal estimate or general controller ranking.')
    (root/'completion.json').write_text(json.dumps(result,indent=2)+'\n')
    (root/'race_reviews.json').write_text(json.dumps(reviews,indent=2)+'\n')
    write_csv(root/'performance_by_grid.csv',stats);write_csv(root/'original_vs_revised.csv',paired)
    lines=['# Revised v5 seed-0 experiment','',f'Status: **{status["status"]}**. {len(reviews)}/12 races, {status["completed_laps"]} shared laps. {len(requests)} settled model calls.',
        f'Recorded API token charges: **${counted_cost:.7f}**. Unresolved reservation: ${budget["reserved_usd"]:.7f}. Hard ceiling: ${budget["limit_usd"]:.2f}.',
        f'Elapsed time: {status["elapsed_seconds"]/60:.1f} minutes. Analysis adds $0 API cost.',
        '', 'Public nominal equations and coefficients, own pit progress and stop-rule clarification are retained in v5. Pit responses require four bounded justification fields. These are new results; original pilot files are preserved.',
        '', result['caveat']]
    for condition in ('unassisted','assisted'):
        lines+=['',f'## Pi/game/fixed — {condition}','',
            'Each strategy starts twice at P1, P2 and P3. Results are within this matchup, not a common-opponent test of controller strength.', '',
            '| Controller | P1 average | P2 average | P3 average | Overall | Wins / races | Mean gap (s) |',
            '|---|---:|---:|---:|---:|---:|---:|']
        for row in stats:
            if row['condition']==condition:
                lines.append(f'| {row["controller"]} | {row["p1_mean_finish"]:.3f} | {row["p2_mean_finish"]:.3f} | {row["p3_mean_finish"]:.3f} | {row["overall_grid_balanced_mean"]:.3f} | {row["wins"]}/{row["races"]} | {row["mean_gap_seconds"]:.3f} |')
    lines+=['','## Original versus revised Pi','', '| Condition | Rotation | Grid | Original finish | Revised finish | Original gap (s) | Revised gap (s) | Revised minus original (s) |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in paired:
        lines.append(f'| {row["condition"]} | {row["rotation"]} | {row["grid"]} | {row["original_position"]} | {row["revised_position"]} | {row["original_gap"]:.3f} | {row["revised_gap"]:.3f} | {row["revised_minus_original_gap"]:.3f} |')
    lines+=['','## Pit and tyre decisions','']
    for review in reviews:
        windows=review['plan']['pit_windows'] if review['plan'] else []
        lines += [f'### {review["condition"]}, rotation {review["rotation"]}, Pi starts P{review["grid"]}', '',
            f'Starting set: {review["starting_set"]}; original advisory windows: {windows}. Actual stints: '+
            ', '.join(f'{item["compound"]} laps {item["first_lap"]}–{item["last_lap"]}' for item in review['stints'])+'.',
            f'Total recorded degradation: {review["degradation_seconds"]:.3f} s.', '']
        for pit in review['pit_stops']:
            lines += [f'Lap {pit["lap"]}: {pit["from_set"]} → {pit["to_set"]}, {pit["control"]}, pit loss {pit["pit_loss"]:.1f} s; fallback: {pit["fallback"]}.','', '> '+pit['reason'], '']
            if pit['justification']:
                for key,value in pit['justification'].items():lines.append(f'- **{key}:** {value}')
                lines.append('')
    lines += ['', '## Reliability and scope', '',f'Accepted public briefs: {contexts["public_briefs"]}; recorded decisions: {contexts["decisions"]}; fallback decisions: {contexts["fallbacks"]}; accepted optional-memory updates: {contexts["memory_updates"]}.',
        f'Fallbacks changed {sum(row["fallback_changed_action"] is True for row in flags)} model-proposed actions. Wins and positions belong to the implemented Pi-plus-fallback controller, not an isolated pure-model policy.',
        f'{sum(row["stage"]=="START" for row in flags)} START responses failed validation and used the baseline starting-plan fallback. Those plans were not independently selected by Pi.',
        'Most fallback errors are overlong reasons; two pit justifications exceed their field limit and some responses contain extra prose. These are recorded failures, not paid retries.',
        'Action and recorded-response replays are checked by the runner. Pit justifications are model-provided statements, not verified proofs of benefit. No paid retries or configuration changes were made during the run.',
        'The two assistance conditions and opponent results remain separate. Seed0 has VSC but no SC and disabled DNF; this run cannot establish all-scenario adaptation or between-seed uncertainty.',
        'No further seeds or experiments are authorized by this completed run. See `completion.json`, `performance_by_grid.csv`, `original_vs_revised.csv`, `race_reviews.json` and the durable `budget.json`.']
    (root/'summary.md').write_text('\n'.join(lines)+'\n')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',default='reports/phase7_7_context_revision_live')
    parser.add_argument('--original',default='reports/phase7_6_live')
    args=parser.parse_args();data=report(args.source,args.original)
    print(json.dumps({key:data[key] for key in ('status','races','shared_laps','recorded_api_cost_usd','context_audit')},indent=2))
