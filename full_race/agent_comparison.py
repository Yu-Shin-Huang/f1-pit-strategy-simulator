"""Phase 7.6 free evaluation matrix and recorded-response replay; no live mode."""
from collections import defaultdict
from dataclasses import replace
from itertools import permutations
from pathlib import Path
import argparse
import hashlib
import json
import math

from full_race.agent_contract import AgentConfig, encode, validate_request
from full_race.agent_memory_smoke import audit_memory_records
from full_race.agent_payoffs import validate_table
from full_race.monte_carlo import run_batch
from full_race.phase_six_evaluation import full_distance_experiment
from full_race.evaluation_report import audit_race, save_batch_evidence, load_batch_evidence


LINEUPS = {
    'pi_fixed_reactive':('pi_fake','fixed','reactive'),
    'pi_game_baseline':('pi_fake','game','baseline'),
    'pi_game_fixed':('pi_fake','game','fixed'),
    'all_pi':('pi_fake',)*3,
    'all_baseline':('baseline',)*3,
    'all_game':('game',)*3,
    'all_fixed':('fixed',)*3,
}


def rotations(lineup):
    return tuple(dict.fromkeys(permutations(lineup)))


def schedule(backend='sdk_fake'):
    base = full_distance_experiment((0,1))
    jobs = []
    for name,lineup in LINEUPS.items():
        for assisted in ((False,True) if 'pi_fake' in lineup else (False,)):
            settings = AgentConfig(pre_race_planning=True,memory_enabled=True,payoff_assistance=assisted,
                                   timeout_seconds=3,max_calls=123,max_request_bytes=32000,payoff_max_bytes=24000)
            short = replace(base,config=replace(base.config,race_laps=6),assignments=rotations(lineup),
                            pi_settings=settings,pi_backend=backend)
            jobs.append((f'integration/{name}_{"on" if assisted else "off"}',short))
    for profiles in permutations(('redbull','mercedes','ferrari')):
        for assisted in (False,True):
            settings = AgentConfig(pre_race_planning=True,memory_enabled=True,payoff_assistance=assisted,
                                   timeout_seconds=3,max_calls=13,max_request_bytes=32000,payoff_max_bytes=24000)
            jobs.append((f'personalities/{"_".join(profiles)}_{"on" if assisted else "off"}',
                         replace(base,config=replace(base.config,race_laps=6),assignments=(LINEUPS['all_pi'],),
                                 pi_settings=settings,pi_backend=backend,pi_profiles=profiles)))
    for name,lineup in LINEUPS.items():
        jobs.append((f'feasibility/{name}',replace(base,seeds=(0,),assignments=(lineup,),pi_backend=backend,
            pi_settings=AgentConfig(pre_race_planning=True,memory_enabled=True,timeout_seconds=3,max_calls=123))))
    fault = jobs[0][1]
    jobs.append(('fault_probe/pi_fixed_reactive',replace(fault,seeds=(0,),assignments=(LINEUPS['pi_fixed_reactive'],),
                  pi_faults=((2,'malformed'),(3,'illegal'),(4,'timeout')))))
    return jobs


def design_counts(jobs):
    races = sum(len(experiment.seeds)*len(experiment.assignments) for _,experiment in jobs)
    laps = sum(experiment.config.race_laps*len(experiment.seeds)*len(experiment.assignments) for _,experiment in jobs)
    fake_calls = sum(len(experiment.seeds)*(1+2*experiment.config.race_laps)*sum(assignment.count('pi_fake')
                     for assignment in experiment.assignments) for _,experiment in jobs)
    return dict(races=races,shared_race_laps=laps,maximum_fake_decision_calls=fake_calls,
                integration_races=sum(len(e.seeds)*len(e.assignments) for _,e in jobs if e.config.race_laps==6),
                integration_laps_per_race=6,
                feasibility_races=sum(len(e.seeds)*len(e.assignments) for _,e in jobs if e.config.race_laps==61),
                feasibility_laps_per_race=61,
                api_requests=0,api_cost_usd=0)


class RecordedResponseTransport:
    paid = False
    verified_token_usage = True
    def __init__(self,records):
        self.records = tuple(attempt for row in records
            for attempt in row.get('attempts',(row,)) if attempt.get('transport_attempted',True))
        self.index = 0
        self.error = None
    def permits_correction(self,request_json):
        return self.index<len(self.records) and self.records[self.index].get('is_correction',False)
    def complete(self,request_json,**kwargs):
        if self.index >= len(self.records):
            self.error='extra response-replay request'; raise AssertionError(self.error)
        row = self.records[self.index]; self.index += 1
        if json.loads(request_json) != row['request']:
            self.error='response-replay observation mismatch'; raise AssertionError(self.error)
        if row['raw_response'] is None: raise TimeoutError('recorded transport failure')
        return row['raw_response']


def replay_responses(experiment,race):
    histories = dict(race.agent_histories)
    transports = {}
    def factory(car_id,settings):
        transports[car_id] = RecordedResponseTransport(histories[car_id])
        return transports[car_id]
    replay = run_batch(replace(experiment,seeds=(race.seed,),assignments=(race.assignment,)),
                       pi_transport_factory=factory).races[0]
    if replay.error or replay.lap_history != race.lap_history:
        raise ValueError(f'response replay failed: {replay.error}')
    if any(transport.error for transport in transports.values()):
        raise ValueError('response replay received an unexpected observation')
    for car,records in replay.agent_histories:
        expected = histories[car]
        if [(row['action'],row['memory_after']) for row in records] != [(row['action'],row['memory_after']) for row in expected]:
            raise ValueError('response replay changed actions or memory')
    if any(transport.index != len(transport.records) for transport in transports.values()):
        raise ValueError('unused response replay records')
    return True


def audit_agents(race):
    starts = dict(race.starting_tires)
    for car,records in race.agent_histories:
        if not records: continue
        laps = len(race.result.environment_result.for_car(car).lap_history)
        if len(records) != 1+2*laps: raise ValueError('missing/post-DNF agent decisions')
        audit_memory_records(records,car)
        if records[0]['action']['set_id'] != starts[car].set_id: raise ValueError('wrong starting record')
        for row in records:
            validate_request(row['request'])
            if row['stage']=='START': continue
            actual = race.lap_history[row['lap']-1].for_car(car).record
            if row['request']['observation']['own']['effective_wear_units'] != actual.effective_wear_units_at_start:
                raise ValueError('agent observed wrong wear')
            if row['stage']=='PACE' and row['action']['mode'] != actual.action.mode.value:
                raise ValueError('pace replay mismatch')
            if row['stage']=='PIT':
                from full_race.models import Pit
                destination = actual.action.set_id if isinstance(actual.action,Pit) else None
                if row['action']['destination_set_id'] != destination: raise ValueError('pit replay mismatch')
            table = row['request']['context']['payoff_forecasts']
            if table is not None: validate_table(table,row['request'])


def cost_proposal(root, measured_bytes):
    # Snapshot list rates, rechecked before any future paid task; never dispatch.
    input_rate,output_rate = .10,.50
    calls = 12*(1+2*61)  # one Pi per race, six rotations, assistance off/on.
    average_bytes = sum(measured_bytes)/len(measured_bytes) if measured_bytes else 8000
    lower_input,upper_input = average_bytes/4+128,average_bytes/2+128
    low = calls*(lower_input*input_rate+150*output_rate)/1e6
    high = calls*(upper_input*input_rate+400*output_rate)/1e6
    maximum = (calls*8192*input_rate + (12*1024+(calls-12)*768)*output_rate)/1e6
    data = dict(status='PROPOSAL_ONLY_NOT_APPROVED',provider='openai',model='gpt-6-luna',
        lineup=['pi','game','fixed'],seeds=[0],rotations=6,assistance_conditions=['off','on'],
        races=12,laps_per_race=61,shared_race_laps=732,maximum_api_calls=calls,
        estimated_cost_usd_range=[round(low,4),round(high,4)],proposed_spending_ceiling_usd=2,
        proposed_input_token_cap_per_call=8192,start_output_token_cap=1024,lap_output_token_cap=768,
        maximum_token_cost_at_snapshot_rates_usd=maximum,
        estimate_method='Observed short-race request bytes / 4 to / 2 plus 128 input overhead tokens; 150–400 output tokens/call. Approximation, not measured billing.',
        input_usd_per_million=input_rate,output_usd_per_million=output_rate,
        pricing_verified_on='2026-11-29',reasoning='off',tools=[],cache_retention='none',automatic_retries=0,
        pricing_source='https://developers.openai.com/api/docs/models/gpt-6-luna',
        caveats=['Must verify pricing and measure/enforce real token counts before approval.',
                 'Tables may be omitted under limits; no retries, tools or automatic compaction.',
                 'Live adapter remains disabled; token-aware spending guard and explicit user permission are required.'],
        live_dispatch_enabled=False,approval_required=True)
    data['proposal_sha256'] = hashlib.sha256(encode(data).encode()).hexdigest()
    (root/'live_pilot_proposal.json').write_text(json.dumps(data,indent=2)+'\n')
    return data


def run_evaluation(root,backend='sdk_fake'):
    root = Path(root); root.mkdir(parents=True,exist_ok=True)
    jobs=schedule(backend); counts=design_counts(jobs)
    ledger=dict(status='RUNNING',design=counts,groups=[],failures=[])
    metrics=[]; payload_bytes=[]; timelines={}; completed=0; shared_laps=0
    from unittest.mock import patch
    with patch('socket.socket.connect',side_effect=AssertionError('offline evaluation forbids Python networking')) as network:
        for name,experiment in jobs:
            print(f'START {name}: {len(experiment.seeds)*len(experiment.assignments)} × {experiment.config.race_laps} laps',flush=True)
            batch=run_batch(experiment,progress=lambda race: print(f'  seed {race.seed} {race.assignment}: {race.error or "PASS"}',flush=True))
            directory=root/name; save_batch_evidence(batch,directory)
            saved=load_batch_evidence(directory/'races.json.gz')
            for race in saved.races:
                if race.error:
                    ledger['failures'].append(dict(group=name,seed=race.seed,assignment=race.assignment,error=race.error))
                    continue
                try:
                    audit_race(race); audit_agents(race)
                    replay_responses(experiment,race)
                except Exception as error:
                    ledger['failures'].append(dict(group=name,seed=race.seed,assignment=race.assignment,
                                                   error=f'audit/replay: {type(error).__name__}: {error}'))
                    continue
                timeline=tuple(lap.car_results[0].record.race_control_state.value for lap in race.lap_history)
                key=(experiment.config.race_laps,race.seed)
                if timeline != timelines.setdefault(key,timeline): raise ValueError('unmatched race control')
                completed+=1; shared_laps+=len(race.lap_history)
                by_car=dict(race.agent_histories)
                profiles=dict(zip((entry.car_id for entry in race.entries),experiment.pi_profiles))
                for grid,(entry,kind) in enumerate(zip(race.entries,race.assignment),1):
                    car=race.result.environment_result.for_car(entry.car_id)
                    finish=race.result.environment_result.final_classification.for_car(entry.car_id)
                    rows=by_car[entry.car_id]
                    metrics.append(dict(group=name,seed=race.seed,assignment=race.assignment,controller=kind,
                        profile=profiles[entry.car_id] if kind=='pi_fake' else None,grid=grid,position=finish.position,
                        retired=car.retired,win=finish.position==1 and not car.retired,
                        total_time=car.total_time,gap=finish.gap_to_leader,decisions=len(rows),
                        fallbacks=sum(row['used_fallback'] for row in rows),
                        memory_rejections=sum(row['memory_status']=='rejected' for row in rows),
                        latency_seconds=list(dict(race.agent_runtime).get(entry.car_id,{}).get('latencies_seconds',())),
                        pit_laps=[lap.lap for lap in car.lap_history if hasattr(lap.action,'set_id')],
                        pace_counts={mode:sum(lap.action.mode.value==mode for lap in car.lap_history) for mode in ('Conserve','Normal','Push')},
                        passes=sum(outcome.applied_to_classification and outcome.branch.value=='PASS' and outcome.attacker_id==entry.car_id
                                   for lap in race.lap_history for outcome in lap.passing_outcomes),
                        race_seconds=race.elapsed_seconds,api_requests=0,api_cost_usd=0))
                    if name.startswith('integration/pi_game_fixed'):
                        payload_bytes.extend(len(encode(row['request']).encode()) for row in rows)
            ledger['groups'].append(dict(name=name,races=len(batch.races),failures=len(batch.failures)))
            (root/'gate.json').write_text(json.dumps(ledger,indent=2)+'\n')
        assert network.call_count==0
    if completed != counts['races'] or shared_laps != counts['shared_race_laps'] or ledger['failures']:
        ledger.update(status='INCOMPLETE',completed_races=completed,completed_shared_laps=shared_laps)
        (root/'gate.json').write_text(json.dumps(ledger,indent=2)+'\n')
        raise ValueError('comparison matrix incomplete')
    statistics=grid_statistics(metrics)
    (root/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    (root/'grid_statistics.json').write_text(json.dumps(statistics,indent=2)+'\n')
    proposal=cost_proposal(root,payload_bytes)
    ledger.update(status='PASS_OFFLINE_PIPELINE',completed_races=completed,completed_shared_laps=shared_laps,
        action_replay=True,response_replay=True,saved_agent_memory_and_physics_audits=True,
        matched_event_timelines=True,network_attempts=0,api_requests=0,api_cost_usd=0,
        verification_reruns_not_independent_observations=True,
        note='Fake-provider outcomes test machinery only. Homogeneous overall mean position is not a strategy ranking.')
    (root/'gate.json').write_text(json.dumps(ledger,indent=2)+'\n')
    lines=['# Phase 7.6 offline comparison', '',f'{completed} races; {shared_laps} shared laps; $0 API cost.', '',
        '107 short six-lap integration/profile/fault races; seven 61-lap feasibility races. '
        'Short seeds 0/1; full seed 0. Same nominal cars, tyre model and 2-second visibility. '
        'Short results are pipeline checks, not full-race/model-performance evidence. '
        'Each mixed matchup rotates all six assignments. Homogeneous lineups use one assignment per seed; '
        'named Pi profiles rotate separately. Pi means the actual SDK with a fake provider.', '',
        '| Group | Controller | Grid | N | Mean finish | Win rate |', '|---|---|---:|---:|---:|---:|']
    for row in statistics:
        lines.append(f"| {row['group']} | {row['controller']} | {row['grid']} | {row['n']} | {row['mean_position']:.3f} | {row['win_rate']:.1%} |")
    lines += ['', 'Live pilot proposal (NOT approved): 12 races × 61 laps, 1,476 maximum API calls, '
              f"estimated ${proposal['estimated_cost_usd_range'][0]:.2f}–${proposal['estimated_cost_usd_range'][1]:.2f}, proposed $2 ceiling. "
              'Actual token accounting and a bounded live adapter are required before requesting approval. No paid run was executed.']
    (root/'summary.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(counts=counts,live_pilot=proposal),indent=2))


def grid_statistics(metrics):
    from full_race.evaluation_report import bootstrap_cluster_mean
    groups=defaultdict(list)
    for row in metrics: groups[(row['group'],row['controller'],row['grid'])].append(row)
    result=[]
    for (group,controller,grid),rows in sorted(groups.items()):
        seeds=defaultdict(list)
        for row in rows: seeds[row['seed']].append(row['position'])
        cluster_means={seed:sum(values)/len(values) for seed,values in seeds.items()}
        result.append(dict(group=group,controller=controller,grid=grid,n=len(rows),
            mean_position=sum(row['position'] for row in rows)/len(rows),
            win_rate=sum(row['win'] for row in rows)/len(rows),seed_groups=len(seeds),
            mean_position_seed_cluster_ci95=bootstrap_cluster_mean(cluster_means),
            inference_note='Rotations cluster by seed; two seeds are exploratory, not precise inference.'))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='reports/phase7_6')
    parser.add_argument('--backend',choices=('mock','sdk_fake'),default='sdk_fake')
    args=parser.parse_args()
    run_evaluation(args.output,args.backend)
