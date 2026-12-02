"""Resume the approved interrupted race; dry-check by default, no paid auto-retry."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
from time import monotonic,sleep
from full_race.agent_contract import encode
from full_race.agent_comparison import audit_agents,replay_responses
from full_race.evaluation_report import load_batch_evidence,save_batch_evidence,audit_race
from full_race.monte_carlo import run_batch
from full_race.pi_live import LiveBudget,AuthorizedPiTransport,PAYOFF_READ_RUN_ID

ROOT=Path('reports/payoff_reading_rotation1')


def cached_state(root):
    root=Path(root);batch=load_batch_evidence(root/'race/races.json.gz');race=batch.races[0]
    records=next(rows for _,rows in race.agent_histories if rows)
    failed=records[-1]
    if not failed['used_fallback'] or failed['stage']!='PIT' or failed['lap']!=14:
        raise ValueError('expected the saved failed lap-14 PIT decision')
    attempts=[attempt for row in records for attempt in row['attempts']]
    if attempts[-1]['raw_response'] is not None or attempts[-1]['transport_error'] is None:
        raise ValueError('not a saved transport failure')
    confirmed=[json.loads(line) for line in (root/'requests.jsonl').read_text().splitlines()]
    if len(attempts)!=len(confirmed)+1:raise ValueError('cached attempt count mismatch')
    for attempt,receipt in zip(attempts[:-1],confirmed):
        if attempt['request']!=receipt['request'] or attempt['raw_response']!=receipt['response']['raw_response']:
            raise ValueError('cached request/receipt mismatch')
    return batch.experiment,attempts[:-1],confirmed,attempts[-1]['request']


class DryReplay:
    paid=False
    verified_token_usage=True
    def __init__(self,cache,target):self.cache=cache;self.target=target;self.index=0;self.reached=False
    def permits_correction(self,request_json):
        return self.index<len(self.cache) and self.cache[self.index]['is_correction']
    def complete(self,request_json,**kwargs):
        request=json.loads(request_json)
        if self.index<len(self.cache):
            entry=self.cache[self.index]
            if request!=entry['request']:raise AssertionError('cached observation changed before retry')
            self.index+=1;return entry['raw_response']
        if request!=self.target:raise AssertionError('failed-decision snapshot changed')
        self.reached=True;raise RuntimeError('offline check reached retry point; no provider invoked')


def dry_check(root=ROOT):
    experiment,cache,receipts,target=cached_state(root);transport=DryReplay(cache,target)
    def progress(*args):
        if transport.reached:raise RuntimeError('expected offline stop')
    run_batch(experiment,lap_progress=progress,pi_transport_factory=lambda *args:transport)
    if not transport.reached or transport.index!=len(cache):raise ValueError('cannot exactly restore saved decision')
    result=dict(status='PASS_OFFLINE_RETRY_RECONSTRUCTION',cached_responses=len(cache),
        retry_stage=target['stage'],retry_lap=target['lap'],observations_exactly_matched=True,api_requests=0)
    (Path(root)/'retry_preflight.json').write_text(json.dumps(result,indent=2)+'\n')
    return experiment,cache,receipts,target


class ResumeTransport(AuthorizedPiTransport):
    def __init__(self,budget,cache,receipts,target):
        super().__init__(budget);self.cache=cache;self.receipts=receipts;self.target=target;self.index=0
        self.live_started=False;self.next_start=0.;self.new_live_attempts=0
    def permits_correction(self,request_json):
        if self.index<len(self.cache):return self.cache[self.index]['is_correction']
        return True
    def complete(self,request_json,**kwargs):
        request=json.loads(request_json)
        if self.index<len(self.cache):
            entry=self.cache[self.index]
            if request!=entry['request']:raise ValueError('reconstructed request differs from saved history')
            self.records.append(deepcopy(self.receipts[self.index]['response']))
            self.index+=1;self.last_charge_usd=0.;self.last_api_requests=0
            return entry['raw_response']
        if not self.live_started:
            if request!=self.target:raise ValueError('retry snapshot differs from failed PIT request')
            self.live_started=True
        wait=max(0,self.next_start-monotonic())
        if wait:sleep(wait)
        self.next_start=monotonic()+2.5;self.new_live_attempts+=1
        return super().complete(request_json,**kwargs)


def execute_retry(root=ROOT):
    root=Path(root);experiment,cache,receipts,target=dry_check(root)
    archive=root/'attempt1'
    if archive.exists():raise ValueError('retry archive exists; inspect state instead of restarting')
    archive.mkdir()
    for name in ('budget.json','status.json','summary.md','completion.json','manifest.json','requests.jsonl'):
        if (root/name).exists():shutil.copyfile(root/name,archive/name)
    shutil.copytree(root/'race',archive/'race')
    budget=LiveBudget.resume_after_user_retry(root/'budget.json',authorized_run=PAYOFF_READ_RUN_ID,user_instruction='try again')
    transport=ResumeTransport(budget,cache,receipts,target);started=monotonic()
    state=dict(status='RECONSTRUCTING',completed_laps=0,planned_laps=61,
        restored_before=dict(stage='PIT',lap=14),cached_responses=len(cache),hard_ceiling_usd=.15)
    (root/'retry_manifest.json').write_text(json.dumps(dict(user_approval='try again',
        preserves_original_cap=True,retained_unknown_cost_usd=budget.data['unresolved_prior_usd'],
        original_snapshot=str(archive),minimum_live_start_interval_seconds=2.5,
        bridge_sha256=hashlib.sha256(Path('scripts/pi_live_bridge.mjs').read_bytes()).hexdigest()),indent=2)+'\n')
    def checkpoint():
        state.update(elapsed_seconds=monotonic()-started,charged_usd=budget.data['charged_usd'],
            unresolved_prior_usd=budget.data.get('unresolved_prior_usd',0.),reserved_usd=budget.data['reserved_usd'],
            maximum_accounted_usd=budget.data['charged_usd']+budget.data.get('unresolved_prior_usd',0.)+budget.data['reserved_usd'],
            api_attempts=len(budget.data['calls']),new_live_attempts=transport.new_live_attempts)
        (root/'status.json').write_text(json.dumps(state,indent=2)+'\n')
    def progress(seed,assignment,lap):
        state['completed_laps']=lap.completed_lap
        state['status']='RUNNING' if transport.live_started else 'RECONSTRUCTING';checkpoint()
        if budget.data['status'] not in ('READY','RUNNING'):raise RuntimeError('spending guard stopped dispatch')
        if transport.live_started and lap.completed_lap%5==0:
            print(f'lap {lap.completed_lap}/61; confirmed ${budget.data["charged_usd"]:.6f}; retained ${budget.data["unresolved_prior_usd"]:.6f}',flush=True)
    checkpoint()
    try:
        batch=run_batch(experiment,lap_progress=progress,pi_transport_factory=lambda *args:transport)
        save_batch_evidence(batch,root/'race')
        if batch.failures:raise RuntimeError(batch.failures[0].error)
        race=load_batch_evidence(root/'race/races.json.gz').races[0]
        audit_race(race);audit_agents(race);replay_responses(experiment,race)
        state.update(status='COMPLETE',action_replay=True,response_replay=True,
            results=[dict(controller=kind,position=race.result.environment_result.final_classification.for_car(entry.car_id).position,
                gap=race.result.environment_result.final_classification.for_car(entry.car_id).gap_to_leader,
                elapsed_seconds=race.result.environment_result.for_car(entry.car_id).total_time)
                for entry,kind in zip(race.entries,race.assignment)])
        budget.data['status']='COMPLETE_WITH_UNRESOLVED_CHARGE';budget.save()
    except BaseException as error:
        state.update(status='STOPPED',error=f'{type(error).__name__}: {error}');raise
    finally:checkpoint()
    print(json.dumps(state,indent=2),flush=True);return state

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',default=str(ROOT))
    parser.add_argument('--execute-manual-retry',action='store_true');args=parser.parse_args()
    if args.execute_manual_retry:execute_retry(args.root)
    else:dry_check(args.root);print('Exact offline reconstruction passed; no provider calls')
