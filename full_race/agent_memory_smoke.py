"""Offline SDK private-memory smoke and deterministic transition audit."""
from dataclasses import replace
from pathlib import Path
import json

from full_race.agent_contract import AgentConfig, MockTransport, encode, request_schema, response_schema
from full_race.agent_controller import OfflineAgentController
from full_race.agent_memory import validate_memory
from full_race.agent_planning import PROFILES
from full_race.agent_smoke import run_smoke
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.models import SelectStartingTire
from full_race.pi_transport import PiSdkTransport
from full_race.passing_report import verify_passing_replay


def audit_memory_records(records, team_id):
    current, revision = None, 0
    for row in records:
        assert row['request']['team_id'] == team_id
        assert row['request']['context']['memory_summary'] == current == row['memory_before']
        if row['memory_status'] == 'accepted':
            assert not row['used_fallback']
            assert json.loads(row['raw_response'])['memory_update'] == row['memory_proposal']
            current = validate_memory(row['memory_proposal'],team_id)
            revision += 1
        else:
            assert row['memory_status'] in ('unchanged','rejected','retained_after_action_failure')
            if row['memory_status'] == 'rejected':
                assert not row['used_fallback'] and row['memory_error']
                try:
                    validate_memory(row['memory_proposal'],team_id)
                except ValueError:
                    pass
                else:
                    raise AssertionError('rejected memory was actually valid')
            elif row['memory_status'] == 'retained_after_action_failure':
                assert row['used_fallback']
            else:
                assert row['memory_proposal'] is None and not row['used_fallback']
        assert row['memory_after'] == current and row['memory_revision'] == revision
        assert len(row['request']['recent_decisions']) <= 2
    return current


def run_memory_smoke(faults=False, sdk=True):
    config, previous, old, _ = run_smoke()
    profiles = ('redbull','mercedes','ferrari')
    entries = tuple(replace(entry,display_name=PROFILES[profile]['name']) for entry,profile in zip(previous.entries,profiles))
    teams = []
    for index,(entry,profile) in enumerate(zip(entries,profiles)):
        failure_map = {2:'invalid_memory',3:'foreign_memory',4:'illegal',5:'malformed',6:'timeout'} if faults and index == 0 else None
        transport = PiSdkTransport(faults=failure_map) if sdk else MockTransport(failure_map)
        teams.append(OfflineAgentController(entry.car_id,config,old[index].plan,transport,
            AgentConfig(pre_race_planning=True,profile=profile,memory_enabled=True,max_calls=13,
                        timeout_seconds=3 if sdk else .03)))
    teams = tuple(teams)
    environment = MultiCarRaceEnvironment(config,entries)
    try:
        result = MultiCarRaceRunner(environment,teams).run_to_finish()
        starts = {team.car_id:SelectStartingTire(team.records[0]['action']['set_id']) for team in teams}
        assert verify_passing_replay(config,entries,starts,environment.history).complete_race
        assert all(car.legal_finish for _,car in result.environment_result.cars)
        for team in teams: assert audit_memory_records(team.records,team.car_id) == team.memory
        return environment,teams
    except Exception:
        for team in teams:
            if hasattr(team.transport,'close'): team.transport.close()
        raise


def main():
    from unittest.mock import patch
    root = Path('reports/phase7_4')
    root.mkdir(parents=True,exist_ok=True)
    Path('schemas/pi_agent_v3.json').write_text(json.dumps(dict(request=request_schema(True,True),
        responses={stage:response_schema(stage,True,True) for stage in ('START','PACE','PIT')}),indent=2)+'\n')
    cases = []
    with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
        for faults in (False,True):
            teams,other = (),()
            try:
                environment,teams = run_memory_smoke(faults)
                replay,other = run_memory_smoke(faults)
                assert environment.history == replay.history
                assert tuple(team.records for team in teams) == tuple(team.records for team in other)
                name = 'faults' if faults else 'valid'
                evidence = {team.car_id:team.records for team in teams}
                (root/f'{name}_decisions.json').write_text(json.dumps(evidence,indent=2)+'\n')
                restored = json.loads((root/f'{name}_decisions.json').read_text())
                for car,records in restored.items(): audit_memory_records(records,car)
                rows = [row for team in teams for row in team.records]
                cases.append(dict(case=name,laps=6,teams=3,decisions=len(rows),
                    fallback_decisions=sum(row['used_fallback'] for row in rows),
                    rejected_memory_updates=sum(row['memory_status']=='rejected' for row in rows),
                    accepted_memory_updates=sum(row['memory_status']=='accepted' for row in rows),
                    maximum_memory_bytes=max(len(encode(row['memory_after']).encode()) for row in rows),
                    legal_finish=True,exact_action_replay=True,fresh_controller_replay=True,
                    reloaded_memory_transition_audit=True))
            finally:
                for team in teams+other: team.transport.close()
        assert network.call_count == 0
    report = dict(status='PASS_OFFLINE_PRIVATE_MEMORY',protocol='pi-agent-v3',cases=cases,
        memory_limit_bytes=1536,recent_action_limit=2,replacement_updates=True,
        sdk_provider='fake',network_attempts=0,api_requests=0,api_cost_usd=0,
        paid_backend_enabled=False,note='No live-model memory quality claim; payoff assistance remains Phase 7.5.')
    (root/'smoke_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__': main()
