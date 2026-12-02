"""Classify saved responses under the new parser; no agents or race reruns."""
import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import socket
import subprocess
from unittest.mock import patch
from full_race.agent_contract import decode_action
from full_race.agent_response_recovery import repair_response,POLICY_VERSION
from full_race.agent_planning import validate_private_plan
from full_race.evaluation_report import load_batch_evidence


def audit(output='reports/response_recovery',sources=('reports/phase7_6_live','reports/phase7_7_context_revision_live')):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    summary=[];cases=[];hashes={}
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network allowed')), \
         patch.object(subprocess,'Popen',side_effect=AssertionError('No Pi/SDK execution allowed')):
        for source in sources:
            source=Path(source);counts=Counter(responses=0,original_fallbacks=0,accepted_locally=0,previous_fallback_now_locally_valid=0,format_warnings=0,needs_correction_or_fallback=0)
            for condition in ('unassisted','assisted'):
                for rotation in range(1,7):
                    path=source/condition/f'rotation_{rotation}'/'races.json.gz'
                    hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
                    batch=load_batch_evidence(path);race=batch.races[0]
                    settings=replace(batch.experiment.pi_settings,response_recovery=True)
                    for car,records in race.agent_histories:
                        for row in records:
                            counts['responses']+=1
                            previous_fallback=row['used_fallback'];counts['original_fallbacks']+=previous_fallback
                            try:
                                normalized,warnings=repair_response(row['raw_response'],settings,row['stage'])
                                action,_,_=decode_action(normalized,row['stage'],row['request']['legal_actions'],settings,with_memory=True)
                                if row['stage']=='START':validate_private_plan(action['private_plan'],car,action['set_id'],race.config)
                                counts['accepted_locally']+=1
                                counts['previous_fallback_now_locally_valid']+=previous_fallback
                                counts['format_warnings']+=len(warnings)
                                if previous_fallback: cases.append(dict(source=str(source),condition=condition,rotation=rotation,
                                    stage=row['stage'],lap=row['lap'],old_error=row['error'],outcome='locally_valid',warnings=warnings,
                                    old_applied_action=row['action'],recovered_proposal=action,
                                    proposal_differs_from_old_execution=action!=row['action']))
                            except (ValueError,TypeError,KeyError) as error:
                                counts['needs_correction_or_fallback']+=1
                                cases.append(dict(source=str(source),condition=condition,rotation=rotation,stage=row['stage'],
                                    lap=row['lap'],old_error=row['error'],outcome='unresolved',new_error=f'{type(error).__name__}: {error}'))
            summary.append(dict(source=str(source),**counts))
    result=dict(status='PASS_OFFLINE_CLASSIFICATION',policy=POLICY_VERSION,sources=summary,source_hashes=hashes,
        pi_or_sdk_runs=0,api_requests=0,api_cost_usd=0,races_rerun=0,
        caveat='Only recorded response validity is reclassified. No alternate race outcomes or new performance claims are inferred.',
        paid_corrections_enabled=False)
    (output/'classification.json').write_text(json.dumps(result,indent=2)+'\n')
    (output/'cases.json').write_text(json.dumps(cases,indent=2)+'\n')
    lines=['# Response recovery — offline implementation','',
        'No Pi agents, SDK sessions, API calls or historical races were rerun. Source artifacts are unchanged.',
        '', '## New opt-in behavior', '',
        '- `AgentConfig(response_recovery=True)` preserves strict historical behavior when disabled.',
        '- Legal actions survive explanation-only length violations: reason is truncated to240 characters; required pit justification fields to140 each. Raw text and warnings are retained.',
        '- Exactly one balanced top-level response object may be extracted from prose/Markdown. Multiple objects, broken outer objects, arrays, duplicate keys, nonfinite values and unknown fields are not silently repaired.',
        '- An invalid/missing action or required pit justification can receive one correction with identical observations, legal actions, private memory, forecasts and stage. Only the instruction includes bounded validation feedback. No history/plan/memory is committed until acceptance.',
        '- Maximum one correction; then legal fallback. No resend after timeout/transport error or hard response/token-budget violation. Call/request/dollar limits still apply.',
        '- All attempts, raw/normalized responses, errors, warnings and aggregate usage are logged. Recorded-response replay consumes both attempts, without calling agents.',
        '- Both existing live authorizations explicitly disallow paid corrections. Fresh approval, estimate and a new call/budget allocation are required before paid correction calls can be enabled.',
        '', '## Saved-response classification', '',
        '| Source | Saved responses | Original fallbacks | Those now locally valid | Still needing correction/fallback |',
        '|---|---:|---:|---:|---:|']
    for row in summary:
        lines.append(f'| {row["source"]} | {row["responses"]} | {row["original_fallbacks"]} | {row["previous_fallback_now_locally_valid"]} | {row["needs_correction_or_fallback"]} |')
    lines+=['',result['caveat'],'', 'See `classification.json` for counts/source hashes and `cases.json` for individual previously rejected responses. Both completed pilots remain evidence for their original strict policy. No paid experiment is authorized by this implementation.']
    (output/'summary.md').write_text('\n'.join(lines)+'\n')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',default='reports/response_recovery')
    args=parser.parse_args();result=audit(args.output)
    print(json.dumps(dict(status=result['status'],sources=result['sources'],api_cost_usd=0),indent=2))
