"""Free v5 context smoke and historical-payload rerun estimate. No live entry point."""
import argparse
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import socket
import subprocess
from unittest.mock import patch
from full_race.agent_contract import AgentConfig,encode,response_schema,validate_request
from full_race.agent_model_brief import model_brief,own_progress,instruction
from full_race.agent_comparison import audit_agents,replay_responses
from full_race.monte_carlo import run_batch
from full_race.phase_six_evaluation import full_distance_experiment
from full_race.evaluation_report import save_batch_evidence,load_batch_evidence


def upgraded_request(row,records,brief,settings):
    request=deepcopy(row['request']); stage=row['stage']
    request['version']='pi-agent-v5'
    request['response_schema']=response_schema(stage,True,True,True)
    request['context']['public_model']=brief
    request['context']['own_progress']=own_progress(request['observation'],stage,row['lap'],records,brief,
                                                  request['context']['private_plan'])
    request['instruction']+=instruction(stage)
    table=request['context']['payoff_forecasts']
    if table is not None and (len(encode(table).encode())>settings.payoff_max_bytes or len(encode(request).encode())>settings.max_request_bytes):
        request['context']['payoff_forecasts']=None
        request['instruction']+=' Numerical forecasts omitted by the payload budget; choose from legal actions.'
    validate_request(request)
    if len(encode(request).encode())>settings.max_request_bytes: raise ValueError('upgraded request exceeds budget')
    return request


def estimate(source,output):
    source=Path(source);output=Path(output); output.mkdir(parents=True,exist_ok=True)
    sdk_calls=[json.loads(line) for line in (source/'requests.jsonl').read_text().splitlines()]
    if len(sdk_calls)!=1476: raise ValueError('expected the completed 12-race seed-0 pilot')
    samples={}; conditions=[]; cursor=0
    for condition in ('unassisted','assisted'):
        byte_delta=0; old_cost=0.; after_table=0; before_table=0
        for rotation in range(1,7):
            batch=load_batch_evidence(source/condition/f'rotation_{rotation}'/'races.json.gz');race=batch.races[0]
            rows=next(rows for _,rows in race.agent_histories if rows)
            start=rows[0]['request']['observation'];brief=model_brief(race.config,start['car_performance'])
            settings=replace(batch.experiment.pi_settings,informed_context=True)
            for row in rows:
                old=sdk_calls[cursor];cursor+=1
                if old['request']!=row['request']: raise ValueError('recorded SDK/request order mismatch')
                request=upgraded_request(row,rows,brief,settings)
                byte_delta+=len(encode(request).encode())-len(encode(row['request']).encode())
                before_table+=row['request']['context']['payoff_forecasts'] is not None
                after_table+=request['context']['payoff_forecasts'] is not None
                usage=old['response']['metadata']['usage']
                old_cost+=(usage['input']*.10+usage['cacheRead']*.01+usage['output']*.50)/1e6
                if row['stage'] not in samples: samples[row['stage']]=request
        calls=738
        # Marginal token estimate, not a tokenizer or a bill. Includes extra system text.
        extra_input_low=byte_delta/4+calls*128
        extra_input_high=byte_delta/2+calls*256
        extra_output_low=12*100  # max 12 pit actions in each six-race condition
        # Allow longer ordinary reasons/plans too; one extra summary per pit, no extra API call.
        output_high=6*256+720*100+12*250
        old_outputs=sum(item['response']['metadata']['usage']['output'] for item in sdk_calls[(0 if condition=='unassisted' else 738):(738 if condition=='unassisted' else 1476)])
        extra_output_high=max(0,output_high-old_outputs)
        conditions.append(dict(condition=condition,races=6,api_calls=738,original_cost_usd=old_cost,
            added_serialized_payload_bytes=byte_delta,extra_input_tokens_range=[extra_input_low,extra_input_high],
            extra_output_tokens_range=[extra_output_low,extra_output_high],
            estimated_cost_usd_range=[old_cost+(extra_input_low*.10+extra_output_low*.50)/1e6,
                old_cost+(extra_input_high*.10+extra_output_high*.50)/1e6],
            original_tables=before_table,retained_tables_in_historical_payloads=after_table))
    result=dict(status='ESTIMATE_ONLY_NOT_AUTHORIZED',model='gpt-6-luna',controller_request_version='pi-agent-v5',
        seeds=[0],lineup=['pi','game','fixed'],grid_rotations=6,assistance=[False,True],races=12,laps_per_race=61,
        shared_laps=732,max_calls=1476,estimated_cost_usd_range=[sum(x['estimated_cost_usd_range'][i] for x in conditions) for i in (0,1)],
        suggested_budget_usd=1.,conditions=conditions,
        rates=dict(input_per_million=.10,output_per_million=.50),pricing_checked_on='2026-12-01',
        pricing_source='https://developers.openai.com/api/docs/models/gpt-6-luna',
        method='Measured historical usage plus serialized v5 payload delta /4 to /2, 128–256 extra system tokens/call, and bounded extra response allowances. Not exact token counts.',
        caveats=['New actions, pit count, notes and table sizes can differ from the historical trajectories.',
                 'Cost range is approximate; existing durable budget guard must be configured for a fresh authorized run.',
                 'No extra explanation calls, retries or reasoning mode; output justifications are not private chain-of-thought.'],
        approval_required=True,live_calls_executed=0)
    (output/'rerun_estimate.json').write_text(json.dumps(result,indent=2)+'\n')
    for stage,request in samples.items(): (output/f'example_{stage.lower()}_request.json').write_text(json.dumps(request,indent=2)+'\n')
    return result


def run(output,source):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network in free estimate')):
        with patch.object(subprocess,'Popen',side_effect=AssertionError('No dispatch in estimate')):
            result=estimate(source,output)
        base=full_distance_experiment((0,)); smoke=[]
        for assisted in (False,True):
            config=replace(base.config,race_laps=6)
            settings=AgentConfig(pre_race_planning=True,memory_enabled=True,informed_context=True,
                payoff_assistance=assisted,timeout_seconds=3,max_request_bytes=32000,payoff_max_bytes=24000,max_calls=13)
            experiment=replace(base,config=config,assignments=(('pi_fake','game','fixed'),),pi_backend='sdk_fake',pi_settings=settings)
            batch=run_batch(experiment); folder=output/('assisted_smoke' if assisted else 'unassisted_smoke')
            save_batch_evidence(batch,folder); batch=load_batch_evidence(folder/'races.json.gz')
            if batch.failures: raise AssertionError(batch.failures[0].error)
            race=batch.races[0]; audit_agents(race); replay_responses(experiment,race)
            records=next(rows for _,rows in race.agent_histories if rows)
            assert all(not row['used_fallback'] for row in records)
            assert all(row['request']['context']['public_model'] for row in records)
            smoke.append(dict(assisted=assisted,races=1,laps=6,decisions=len(records),fallbacks=0,
                validated_pit_justifications=sum(row.get('pit_justification') is not None for row in records),
                action_replay=race.replay_verified,response_replay=True))
    completion=dict(status='PASS_OFFLINE_V5',api_calls=0,api_cost_usd=0,smoke=smoke,
        historical_payloads_validated=1476,live_rerun_approved=False,estimate=result['estimated_cost_usd_range'])
    (output/'completion.json').write_text(json.dumps(completion,indent=2)+'\n')
    lines=['# Offline Pi context revision and seed-0 rerun estimate','',
        'No live calls, installation or environment modifications. Original pilot artifacts remain unchanged.',
        '', '## Changes', '',
        '- Opt-in v5 requests retain the public nominal tyre equations, coefficients, wear-unit conversion, pace effects, warm-up, pit costs, VSC/SC overrides and numeric examples every decision.',
        '- Explicit one-stop legality, maximum-two versus minimum-two-compound distinction, factual own stop history, remaining stop budget and compound-rule status.',
        '- Pitting requires four checkable justification fields (140 characters each), aiming for 100–150 total justification tokens. Staying omits them. Missing/invalid fields trigger the usual legal fallback, with no retry.',
        '- Existing output caps remain unchanged. Old v1–v4 records keep their schemas and replay compatibility. No solved fixed plan, Nash equilibrium, rival private wear or future draw is added.',
        '', '## Free validation', '',
        'All 1,476 historical requests upgraded and validated for payload/privacy/schema budgets. Two six-lap real-SDK fake-provider smokes and recorded-response/action replays pass with zero fallback. These fixtures do not establish better live performance.',
        '', '## Proposed rerun — not authorized or executed', '',
        'Seed 0; Pi/game/fixed; all six grid assignments; payoff assistance off/on; 12 × 61 laps = 732 shared laps, maximum 1,476 calls.',
        f'Estimated total token cost: **${result["estimated_cost_usd_range"][0]:.2f}–${result["estimated_cost_usd_range"][1]:.2f}**. Suggested budget: **$1**; any hard stop needs a fresh approved run configuration.',
        'Estimate uses recorded usage plus marginal payload bytes and response allowances, not a live tokenizer or quote. Extra input dominates the increase; pit justifications share the existing decision call.',
        '', 'See `rerun_estimate.json`, v5 example requests, and the smoke evidence. Prior seed-0 results remain development data, separate from any revised-controller collection.']
    (output/'summary.md').write_text('\n'.join(lines)+'\n')
    return completion

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='reports/phase7_7_context_revision')
    parser.add_argument('--source',default='reports/phase7_6_live')
    args=parser.parse_args();print(json.dumps(run(args.output,args.source),indent=2))
