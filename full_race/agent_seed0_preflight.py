"""Migrate historical seed-0 receipts and verify recovery offline. No live mode."""
import argparse
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import socket
import statistics
import subprocess
from unittest.mock import patch

from full_race.agent_checkpoint import RaceCheckpoint, checkpoint_identity, atomic_json
from full_race.agent_contract import encode
from full_race.evaluation_report import load_batch_evidence, save_batch_evidence
from full_race.monte_carlo import run_batch
from full_race.pi_live import INPUT_BOUND


class OfflineBoundary:
    paid=False
    verified_token_usage=True

    def __init__(self,target):
        self.target=target
        self.reached=False

    def complete(self,request_json,**options):
        if json.loads(request_json)!=self.target:
            raise AssertionError('uncached request differs from the historical failure')
        self.reached=True
        raise RuntimeError('offline boundary reached; no provider dispatched')


def migrate(source,output):
    source,output=Path(source),Path(output)
    protected=[source/name for name in ('budget.json','requests.jsonl','failed_provider_request.json','race/races.json.gz')]
    hashes={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in protected}
    batch=load_batch_evidence(source/'race/races.json.gz')
    if len(batch.races)!=1:
        raise ValueError('expected one stopped race')
    race=batch.races[0]
    if race.seed!=0 or race.assignment!=('pi_fake','game','fixed'):
        raise ValueError('unexpected seed/rotation')
    records=next(rows for _,rows in race.agent_histories if rows)
    failed=records[-1]
    if not failed['used_fallback'] or failed['stage']!='PIT' or failed['lap']!=26:
        raise ValueError('expected stopped PIT26 record')
    attempts=[attempt for record in records for attempt in record['attempts']]
    receipts=[json.loads(line) for line in (source/'requests.jsonl').read_text().splitlines()]
    ledger=json.loads((source/'budget.json').read_text())
    target=json.loads((source/'failed_provider_request.json').read_text())
    if ledger['status']!='STOPPED_UNCERTAIN' or attempts[-1]['request']!=target:
        raise ValueError('historical stop/target mismatch')
    if attempts[-1]['raw_response'] is not None or len(attempts)!=len(receipts)+1:
        raise ValueError('uncertain response or receipt count mismatch')
    output.mkdir(parents=True,exist_ok=True)
    checkpoint_root=output/'checkpoints'
    checkpoint=RaceCheckpoint(checkpoint_root/f'{race.seed}_{"_".join(race.assignment)}',
        checkpoint_identity(batch.experiment,race.seed,race.assignment))
    settings=batch.experiment.pi_settings
    rows=[]
    for attempt,receipt in zip(attempts[:-1],receipts):
        if attempt['request']!=receipt['request'] or attempt['raw_response']!=receipt['response']['raw_response']:
            raise ValueError('receipt does not exactly match saved controller attempt')
        if ledger['calls'][receipt['call']-1]['status']!='SETTLED':
            raise ValueError('successful receipt not settled in the original ledger')
        stage=attempt['request']['stage']
        cap=settings.start_max_output_tokens if stage=='START' else settings.memory_max_output_tokens
        rows.append(dict(request_json=encode(attempt['request']),
            options=dict(timeout_seconds=settings.timeout_seconds,max_output_tokens=cap),
            status='COMPLETE',raw_response=attempt['raw_response'],source_call_id=receipt['call']))
    rows.append(dict(request_json=encode(target),
        options=dict(timeout_seconds=settings.timeout_seconds,max_output_tokens=settings.memory_max_output_tokens),
        status='FAILED',error=attempts[-1]['transport_error'],source_call_id=ledger['calls'][-1]['id']))
    checkpoint.data['calls'][failed['team_id']]=rows
    checkpoint.data['migration']=dict(source_hashes=hashes,source_responses=len(receipts),
        excludes_historical_failed_fallback=True)
    for record in records[:-1]:
        if record['used_fallback']:
            raise ValueError('prior fallback needs explicit migration handling')
        checkpoint.validated(record['team_id'],record)
    checkpoint.save()
    boundary=OfflineBoundary(target)
    with patch.object(socket.socket,'connect',side_effect=AssertionError('network forbidden')), \
         patch.object(subprocess,'Popen',side_effect=AssertionError('Pi/SDK dispatch forbidden')):
        reconstructed=run_batch(batch.experiment,checkpoint_dir=checkpoint_root,resume=True,
            pi_transport_factory=lambda *_:boundary)
    replay=reconstructed.races[0]
    if not boundary.reached or len(reconstructed.failures)!=1 or len(replay.lap_history)!=25:
        raise AssertionError('reconstruction did not stop immediately before PIT26')
    if replay.lap_history!=race.lap_history[:25]:
        raise AssertionError('completed physical laps differ from historical evidence')
    if replay.decision_log!=tuple(item for item in race.decision_log if item.lap is None or item.lap<=25):
        raise AssertionError('executed decisions differ before the rejected lap')
    replay_records=next(rows for _,rows in replay.agent_histories if rows)
    if len(replay_records)!=len(records)-1:
        raise AssertionError('validated decision count differs')
    for original,restored in zip(records[:-1],replay_records):
        for key in ('request','action','memory_after','memory_revision'):
            if original[key]!=restored[key]:
                raise AssertionError(f'private history mismatch: {key}')
    if any(hashlib.sha256(path.read_bytes()).hexdigest()!=hashes[str(path)] for path in protected):
        raise AssertionError('historical evidence was changed')
    save_batch_evidence(reconstructed,output/'offline_reconstruction')
    prior=ledger['charged_usd']+ledger.get('unresolved_prior_usd',0)+ledger['reserved_usd']
    costs=[ledger['calls'][receipt['call']-1]['charged_usd'] for receipt in receipts if receipt['request']['stage']=='PIT'][-10:]
    cap=settings.memory_max_output_tokens
    bound=(INPUT_BOUND*.125+cap*.50)/1e6
    report=dict(status='PASS_OFFLINE_MIGRATION',seed=0,assignment=list(race.assignment),
        completed_laps_verified=25,pending_decision=dict(stage='PIT',lap=26,team_id=failed['team_id']),
        cached_responses=len(receipts),validated_decisions=len(replay_records),
        source_hashes=hashes,historical_files_unchanged=True,
        api_requests=0,api_cost_usd=0,live_diagnostic_authorized=False,
        proposed_diagnostic=dict(maximum_new_calls=1,automatic_retries=0,correction_calls=0,
            expected_cost_usd=statistics.median(costs),basis='median of last ten successful historical PIT calls; not a current price quote',
            conservative_reservation_usd=bound,current_maximum_accounted_usd=prior,
            maximum_accounted_after_one_call_usd=prior+bound,original_race_ceiling_usd=ledger['limit_usd'],
            stops_after_decision=True,full_race_resume_authorized=False),
        caveat='The previous rejected request remains unchanged. Offline recovery does not explain or resolve the rejection.')
    atomic_json(output/'completion.json',report)
    atomic_json(output/'pending_request.json',target)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',default='reports/payoff_reading_rotation1')
    parser.add_argument('--output',default='reports/seed0_recovery_preflight')
    args=parser.parse_args()
    print(json.dumps(migrate(args.source,args.output),indent=2))
