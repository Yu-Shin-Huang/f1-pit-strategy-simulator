"""Conversationally authorized 12-race Pi/game/fixed pilot. No automatic retries."""
import argparse
from dataclasses import replace
import json
import hashlib
from pathlib import Path
from time import monotonic
from full_race.agent_contract import AgentConfig
from full_race.agent_baseline import baseline_agent_settings,PROMPT_PROFILE
from full_race.agent_comparison import rotations,audit_agents,replay_responses,grid_statistics
from full_race.phase_six_evaluation import full_distance_experiment
from full_race.monte_carlo import run_batch
from full_race.evaluation_report import save_batch_evidence,load_batch_evidence,audit_race
from full_race.pi_live import LiveBudget,AuthorizedPiTransport,RUN_ID,REVISION_RUN_ID


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorized-run',required=True,choices=[RUN_ID,REVISION_RUN_ID])
    parser.add_argument('--output')
    args=parser.parse_args(); informed=args.authorized_run==REVISION_RUN_ID
    root=Path(args.output or ('reports/phase7_7_context_revision_live' if informed else 'reports/phase7_6_live')); root.mkdir(parents=True,exist_ok=True)
    budget=LiveBudget(root/'budget.json',authorized_run=args.authorized_run)
    base=full_distance_experiment((0,)); metrics=[]; races=0; laps=0; started=monotonic(); timelines=[]
    status=dict(status='RUNNING',api_model='gpt-6-luna',planned_races=12,laps_per_race=61,
        maximum_calls=1476,notify_usd=budget.data['notify_usd'],stop_usd=budget.data['limit_usd'],seed=0,completed_races=0,
        request_version='pi-agent-v5' if informed else 'pi-agent-v3/v4',
        note='pi_fake is the legacy controller kind; every Pi transport in this run is the LIVE SDK.')
    manifest=dict(run_id=args.authorized_run,provider='openai',model='gpt-6-luna',request_version=status['request_version'],
        races=12,laps_per_race=61,seed=0,grid_rotations=6,assistance_conditions=[False,True],lineup=['pi','game','fixed'],
        maximum_api_calls=1476,hard_ceiling_usd=budget.data['limit_usd'],notify_usd=budget.data['notify_usd'],
        input_token_reservation_bound=65536,start_output_token_cap=1024,lap_output_token_cap=768,
        pricing=budget.data['pricing'],pricing_source='https://developers.openai.com/api/docs/models/gpt-6-luna',
        pricing_checked_on='2026-12-01',reasoning='none',service_tier='default',tools=[],automatic_retries=0,
        public_model_brief=informed,pit_justifications=informed,
        prompt_profile=PROMPT_PROFILE if informed else 'legacy-v3-v4',
        bridge_sha256=hashlib.sha256(Path('scripts/pi_live_bridge.mjs').read_bytes()).hexdigest())
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    def checkpoint():
        status.update(completed_races=races,completed_laps=laps,elapsed_seconds=monotonic()-started,
            charged_usd=budget.data['charged_usd'],reserved_usd=budget.data['reserved_usd'],
            api_calls=len(budget.data['calls']))
        (root/'status.json').write_text(json.dumps(status,indent=2)+'\n')
        (root/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    checkpoint()
    try:
        for assisted in (False,True):
            for index,assignment in enumerate(rotations(('pi_fake','game','fixed')),1):
                name=f'{"assisted" if assisted else "unassisted"}/rotation_{index}'
                print(f'START {name} {assignment}',flush=True)
                settings=(baseline_agent_settings(payoff_assistance=assisted) if informed else
                    AgentConfig(pre_race_planning=True,memory_enabled=True,payoff_assistance=assisted,informed_context=False,
                    timeout_seconds=75,max_calls=123,max_output_tokens=768,start_max_output_tokens=1024,
                    memory_max_output_tokens=768,max_request_bytes=32000,payoff_max_bytes=24000))
                experiment=replace(base,assignments=(assignment,),pi_settings=settings)
                def progress(seed,order,lap):
                    if budget.data['status']!='RUNNING': raise RuntimeError('Spending guard stopped live work')
                    if lap.completed_lap%5==0:
                        print(f'PROGRESS {name} lap {lap.completed_lap}/61 cost=${budget.data["charged_usd"]:.6f}',flush=True)
                    checkpoint()
                batch=run_batch(experiment,lap_progress=progress,
                    checkpoint_dir=root/name/'checkpoints',
                    pi_transport_factory=lambda car,config: AuthorizedPiTransport(budget))
                save_batch_evidence(batch,root/name)
                batch=load_batch_evidence(root/name/'races.json.gz')
                if batch.failures: raise RuntimeError(batch.failures[0].error)
                race=batch.races[0]; audit_race(race); audit_agents(race); replay_responses(experiment,race)
                timeline=[lap.car_results[0].record.race_control_state.value for lap in race.lap_history]
                if timelines and timeline!=timelines[0]: raise ValueError('unmatched control timeline')
                timelines.append(timeline)
                histories=dict(race.agent_histories)
                for grid,(entry,kind) in enumerate(zip(race.entries,assignment),1):
                    car=race.result.environment_result.for_car(entry.car_id)
                    finish=race.result.environment_result.final_classification.for_car(entry.car_id)
                    records=histories[entry.car_id]
                    metrics.append(dict(group='assisted' if assisted else 'unassisted',seed=0,
                        rotation=index,controller='pi' if kind=='pi_fake' else kind,grid=grid,
                        position=finish.position,win=finish.position==1 and not car.retired,retired=car.retired,
                        total_time=car.total_time,gap=finish.gap_to_leader,decisions=len(records),
                        fallbacks=sum(row['used_fallback'] for row in records),
                        payoff_tables_sent=sum(row['payoff_info']['status']=='included' for row in records),
                        memory_rejections=sum(row['memory_status']=='rejected' for row in records),
                        pit_laps=[lap.lap for lap in car.lap_history if hasattr(lap.action,'set_id')],
                        pace_counts={mode:sum(lap.action.mode.value==mode for lap in car.lap_history) for mode in ('Conserve','Normal','Push')}))
                races+=1; laps+=len(race.lap_history); checkpoint()
                print(f'COMPLETE {name}: {[(row["controller"],row["position"]) for row in metrics[-3:]]} cost=${budget.data["charged_usd"]:.6f}',flush=True)
                pi=next(row for row in metrics[-3:] if row['controller']=='pi')
                if pi['fallbacks']>max(3,pi['decisions']*.10): raise RuntimeError('Too many Pi fallbacks; stop to inspect, no paid retries')
        status.update(status='COMPLETE',action_replay=True,response_replay=True,matched_event_timelines=True)
        budget.data['status']='COMPLETE'; budget.save()
    except BaseException as error:
        status.update(status='STOPPED',error=f'{type(error).__name__}: {error}')
        checkpoint(); raise
    finally:
        checkpoint()
        stats=grid_statistics(metrics)
        (root/'grid_statistics.json').write_text(json.dumps(stats,indent=2)+'\n')
        lines=['# '+('Revised v5 seed-0 Pi pilot' if informed else 'Phase 7.6 live Pi pilot'),'',f'Status: {status["status"]}. Completed races: {races}/12; shared laps: {laps}.',
            f'GPT-6-luna recorded token charges: ${budget.data["charged_usd"]:.6f}; unresolved reservation: ${budget.data["reserved_usd"]:.6f}.',
            '', 'Seed 0 only; exploratory results, no statistical superiority claim. All six grid rotations per assistance condition.',
            'Pi is the LIVE SDK. Stored legacy controller kind pi_fake does not describe the provider backend.',
            '', '| Assistance | Controller | Grid | Races | Mean finish | Win rate |', '|---|---|---:|---:|---:|---:|']
        for row in stats:
            lines.append(f'| {row["group"]} | {row["controller"]} | {row["grid"]} | {row["n"]} | {row["mean_position"]:.3f} | {row["win_rate"]:.1%} |')
        (root/'summary.md').write_text('\n'.join(lines)+'\n')
        print(json.dumps(status,indent=2),flush=True)

if __name__=='__main__': main()
