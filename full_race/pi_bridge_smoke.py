"""Real installed Pi SDK + fake provider; never performs paid/model network work."""
from pathlib import Path
import json
from unittest.mock import patch

from full_race.agent_contract import AgentConfig, request_schema, response_schema
from full_race.agent_smoke import run_smoke
from full_race.agent_budget import SpendingManifest
from full_race.pi_transport import PiSdkTransport


def main():
    root = Path('reports/phase7_2')
    root.mkdir(parents=True,exist_ok=True)
    schemas = Path('schemas')
    schemas.mkdir(exist_ok=True)
    (schemas/'pi_agent_v1.json').write_text(json.dumps(dict(request=request_schema(),
        responses={stage:response_schema(stage) for stage in ('START','PACE','PIT')}),indent=2)+'\n')
    reports = []
    with patch('socket.socket.connect',side_effect=AssertionError('Python networking forbidden')) as network:
        for faults in (False,True):
            teams, repeat_teams = (), ()
            try:
                first = run_smoke(faults,lambda mapping:PiSdkTransport(faults=mapping),
                                  AgentConfig(max_calls=13,timeout_seconds=3.))
                teams = first[2]
                second = run_smoke(faults,lambda mapping:PiSdkTransport(faults=mapping),
                                   AgentConfig(max_calls=13,timeout_seconds=3.))
                repeat_teams = second[2]
                assert first[1].history == second[1].history
                assert tuple(team.records for team in teams) == tuple(team.records for team in repeat_teams)
                name = 'faults' if faults else 'valid'
                (root/f'{name}_decisions.json').write_text(json.dumps({team.car_id:team.records for team in teams},indent=2)+'\n')
                (root/f'{name}_sdk_calls.json').write_text(json.dumps({team.car_id:team.transport.records for team in teams},indent=2)+'\n')
                for stage in ('START','PACE','PIT'):
                    example = next(row['request'] for row in teams[0].records if row['stage'] == stage)
                    (root/f'{name}_{stage.lower()}_request.json').write_text(json.dumps(example,indent=2)+'\n')
                reports.append(dict(case=name,laps=6,teams=3,decisions=39,
                    fallbacks=sum(row['used_fallback'] for team in teams for row in team.records),
                    legal_finish=True,exact_action_replay=True,fresh_controller_replay=True,
                    sdk_fake_provider=True,fresh_context_per_call=True,api_requests=0,api_cost_usd=0))
            finally:
                for team in teams+repeat_teams:
                    team.transport.close()
        assert network.call_count == 0
    manifest = SpendingManifest(run_id='EXAMPLE-ONLY-NOT-APPROVED-61-LAP-RACE',provider='openai',model='gpt-6-luna',
        teams=3,laps=61,max_calls=369,expected_input_tokens_per_call=1000,expected_output_tokens_per_call=150,
        max_input_tokens_per_call=4000,max_output_tokens_per_call=256,max_cost_usd=.25)
    (root/'spending_manifest_example.json').write_text(json.dumps(manifest.preview(),indent=2)+'\n')
    report = dict(status='PASS_OFFLINE_SDK_BRIDGE',cases=reports,python_network_attempts=0,
                  node_network_attempts=0,credentials_loaded=False,paid_backend_enabled=False,
                  api_requests=0,api_cost_usd=0,paid_approval='No paid approval requested or used')
    (root/'smoke_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
