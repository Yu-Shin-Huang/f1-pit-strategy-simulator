"""Prepare by default; --execute requires fresh conversational spending approval."""
import argparse
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from time import monotonic
from full_race.agent_contract import encode,validate_request
from full_race.agent_payoff_guidance import payoff_instruction,GUIDANCE_VERSION
from full_race.agent_comparison import audit_agents,replay_responses
from full_race.evaluation_report import load_batch_evidence,save_batch_evidence,audit_race
from full_race.monte_carlo import run_batch
from full_race.pi_live import LiveBudget,AuthorizedPiTransport,PAYOFF_READ_RUN_ID

SOURCE=Path('reports/phase7_7_context_revision_live/assisted/rotation_1/races.json.gz')
OUTPUT=Path('reports/payoff_reading_rotation1')
CAP_INSTRUCTION=' Keep reason at most 240 characters and pit justification fields at most 140 characters; return one JSON object without prose.'


def prepare(output=OUTPUT):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    batch=load_batch_evidence(SOURCE);race=batch.races[0]
    rows=next(rows for _,rows in race.agent_histories if rows)
    sdk=next(rows for _,rows in race.sdk_histories if rows)
    delta=0;included=0;examples={}
    settings=replace(batch.experiment.pi_settings,response_recovery=True,payoff_guidance=True,max_calls=246)
    for row in rows:
        request=deepcopy(row['request']);request['instruction']+=CAP_INSTRUCTION
        table=request['context']['payoff_forecasts']
        guidance=payoff_instruction() if table is not None else ''
        request['instruction']+=guidance
        if table is not None and (len(encode(table).encode())>settings.payoff_max_bytes or len(encode(request).encode())>settings.max_request_bytes):
            request['context']['payoff_forecasts']=None
            if guidance:request['instruction']=request['instruction'][:-len(guidance)]
            request['instruction']+=' Numerical forecasts omitted by the payload budget; choose from legal actions.'
        validate_request(request)
        if len(encode(request).encode())>settings.max_request_bytes:raise ValueError('prepared request exceeds budget')
        delta+=len(encode(request).encode())-len(encode(row['request']).encode())
        included+=request['context']['payoff_forecasts'] is not None
        if row['stage'] not in examples:examples[row['stage']]=request
    old_cost=sum((row['metadata']['usage']['input']*.10+row['metadata']['usage']['output']*.50+
                  row['metadata']['usage']['cacheRead']*.01)/1e6 for row in sdk)
    low=old_cost+delta/4*.10/1e6
    high=old_cost+delta/2*.10/1e6+123*100*.50/1e6+.003  # allowance for two full-context corrections
    manifest=dict(status='AWAITING_COST_APPROVAL',run_id=PAYOFF_READ_RUN_ID,
        model='gpt-6-luna',policy=GUIDANCE_VERSION,seeds=[0],races=1,laps=61,rotation=1,
        grid=['pi','game','fixed'],assistance=True,primary_decisions=123,max_api_calls=246,
        correction_limit_per_decision=1,hard_ceiling_usd=.15,notify_usd=.12,
        previous_matching_race_cost_usd=old_cost,estimated_cost_usd_range=[round(low,6),round(high,6)],
        forecast_tables_retained=included,added_historical_payload_bytes=delta,
        pricing=dict(input_per_million=.10,output_per_million=.50),
        pricing_source='https://developers.openai.com/api/docs/models/gpt-6-luna',
        method='Measured matching-race cost + marginal serialized bytes/4 to /2 + longer-output/two-correction allowance. Not exact tokenization.',
        caveats=['Changed decisions, table sizes and correction frequency can change cost; dollar cap can stop an incomplete race.',
                 'Environment seed matches, but model responses are not seeded; response-recovery policy also differs from the prior pilot.'],
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),approval_required=True,paid_calls_executed=0)
    (output/'proposal.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for stage,example in examples.items():
        (output/f'example_{stage.lower()}_request.json').write_text(json.dumps(example,indent=2)+'\n')
    return replace(batch.experiment,pi_settings=settings),manifest


def execute(experiment,proposal,output):
    # Call only AFTER fresh conversational approval. Creating a manifest/CLI flag does not grant permission.
    output=Path(output)
    budget=LiveBudget(output/'budget.json',authorized_run=PAYOFF_READ_RUN_ID,max_calls=246)
    manifest={**proposal,'status':'USER_APPROVED_EXECUTION','bridge_sha256':hashlib.sha256(Path('scripts/pi_live_bridge.mjs').read_bytes()).hexdigest()}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    started=monotonic();state=dict(status='RUNNING',completed_laps=0,model='gpt-6-luna',hard_ceiling_usd=.15)
    def checkpoint():
        state.update(elapsed_seconds=monotonic()-started,charged_usd=budget.data['charged_usd'],
            reserved_usd=budget.data['reserved_usd'],api_attempts=len(budget.data['calls']))
        (output/'status.json').write_text(json.dumps(state,indent=2)+'\n')
    def progress(seed,assignment,lap):
        state['completed_laps']=lap.completed_lap;checkpoint()
        if budget.data['status']!='RUNNING':raise RuntimeError('budget stopped dispatch')
        if lap.completed_lap%5==0:print(f'lap {lap.completed_lap}/61; ${budget.data["charged_usd"]:.6f}',flush=True)
    checkpoint()
    try:
        batch=run_batch(experiment,lap_progress=progress,
            checkpoint_dir=output/'checkpoints',
            pi_transport_factory=lambda car,settings:AuthorizedPiTransport(budget))
        save_batch_evidence(batch,output/'race')
        if batch.failures:raise RuntimeError(batch.failures[0].error)
        race=load_batch_evidence(output/'race/races.json.gz').races[0]
        audit_race(race);audit_agents(race);replay_responses(experiment,race)
        records=next(records for _,records in race.agent_histories if records)
        state.update(status='COMPLETE',action_replay=True,response_replay=True,
            format_warnings=sum(bool(row.get('format_warnings')) for row in records),
            correction_decisions=sum(row.get('correction_attempted',False) for row in records),
            fallbacks=sum(row['used_fallback'] for row in records),
            results=[dict(controller=kind,position=race.result.environment_result.final_classification.for_car(entry.car_id).position,
                gap=race.result.environment_result.final_classification.for_car(entry.car_id).gap_to_leader,
                elapsed_seconds=race.result.environment_result.for_car(entry.car_id).total_time)
                for entry,kind in zip(race.entries,race.assignment)])
        budget.data['status']='COMPLETE';budget.save()
    except BaseException as error:
        state.update(status='STOPPED',error=f'{type(error).__name__}: {error}');raise
    finally:checkpoint()
    print(json.dumps(state,indent=2),flush=True)
    return state

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default=str(OUTPUT));parser.add_argument('--execute',action='store_true')
    args=parser.parse_args();experiment,proposal=prepare(args.output)
    if args.execute:execute(experiment,proposal,args.output)
    else:print(json.dumps(proposal,indent=2))
