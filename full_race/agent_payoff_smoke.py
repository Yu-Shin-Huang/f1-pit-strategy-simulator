"""Assisted/unassisted/over-budget cases through real Pi SDK, fake provider only."""
from pathlib import Path
import json

from full_race.agent_contract import AgentConfig, MockTransport, encode, request_schema, response_schema
from full_race.agent_controller import OfflineAgentController
from full_race.agent_memory_smoke import run_memory_smoke, audit_memory_records
from full_race.agent_payoffs import validate_table
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.models import SelectStartingTire
from full_race.pi_transport import PiSdkTransport
from full_race.passing_report import verify_passing_replay


def run_payoff_smoke(assisted=True, budget=24000, sdk=True, request_budget=32000):
    previous,old = run_memory_smoke(sdk=False)
    config = previous.config
    teams = tuple(OfflineAgentController(team.car_id,config,team.plan,PiSdkTransport() if sdk else MockTransport(),
        AgentConfig(pre_race_planning=True,profile=team.agent_config.profile,memory_enabled=True,
                    payoff_assistance=assisted,payoff_max_bytes=budget,max_request_bytes=request_budget,
                    max_calls=13,timeout_seconds=3 if sdk else .1)) for team in old)
    environment = MultiCarRaceEnvironment(config,previous.entries)
    try:
        result = MultiCarRaceRunner(environment,teams).run_to_finish()
        starts = {team.car_id:SelectStartingTire(team.records[0]['action']['set_id']) for team in teams}
        assert verify_passing_replay(config,previous.entries,starts,environment.history).complete_race
        assert all(car.legal_finish for _,car in result.environment_result.cars)
        for team in teams:
            audit_memory_records(team.records,team.car_id)
            for row in team.records:
                table = row['request']['context']['payoff_forecasts']
                if table is not None: validate_table(table,row['request'])
        return environment,teams
    except Exception:
        for team in teams:
            if hasattr(team.transport,'close'): team.transport.close()
        raise


def main():
    from unittest.mock import patch
    root = Path('reports/phase7_5')
    root.mkdir(parents=True,exist_ok=True)
    Path('schemas/pi_agent_v4.json').write_text(json.dumps(dict(request=request_schema(True,True,True),
        responses={stage:response_schema(stage,True,True) for stage in ('START','PACE','PIT')}),indent=2)+'\n')
    reports = []
    unassisted_history = None
    with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
        for name,enabled,budget in (('unassisted',False,24000),('assisted',True,24000),('table_budget',True,1)):
            teams,other = (),()
            try:
                environment,teams = run_payoff_smoke(enabled,budget)
                repeated,other = run_payoff_smoke(enabled,budget)
                assert environment.history == repeated.history
                assert tuple(team.records for team in teams) == tuple(team.records for team in other)
                if unassisted_history is None: unassisted_history = environment.history
                else: assert environment.history == unassisted_history  # Fake provider makes no strategic recommendation.
                evidence = {team.car_id:team.records for team in teams}
                (root/f'{name}_decisions.json').write_text(json.dumps(evidence,indent=2)+'\n')
                restored = json.loads((root/f'{name}_decisions.json').read_text())
                for car,rows in restored.items():
                    audit_memory_records(rows,car)
                    for row in rows:
                        table = row['request']['context']['payoff_forecasts']
                        if table is not None: validate_table(table,row['request'])
                rows = [row for team in teams for row in team.records]
                if name == 'assisted':
                    for stage in ('PACE','PIT'):
                        example = next(row for row in teams[2].records if row['stage']==stage)
                        (root/f'example_{stage.lower()}_table.json').write_text(json.dumps(example['request']['context']['payoff_forecasts'],indent=2)+'\n')
                reports.append(dict(case=name,laps=6,teams=3,decisions=len(rows),
                    tables_sent=sum(row['payoff_info']['status']=='included' for row in rows),
                    budget_omissions=sum(row['payoff_info']['status'].startswith('omitted_') for row in rows),
                    fallback_actions=sum(row['used_fallback'] for row in rows),
                    maximum_request_bytes=max(len(encode(row['request']).encode()) for row in rows),
                    maximum_table_bytes=max(row['payoff_info']['table_bytes'] for row in rows),
                    legal_finish=True,exact_action_replay=True,fresh_controller_replay=True,
                    saved_coverage_and_memory_audit=True))
            finally:
                for team in teams+other: team.transport.close()
        assert network.call_count == 0
    report = dict(status='PASS_OFFLINE_UNSOLVED_PAYOFF_ASSISTANCE',protocol='pi-agent-v4',cases=reports,
        api_requests=0,network_attempts=0,api_cost_usd=0,paid_backend_enabled=False,
        sdk_provider='fake',note='Forecast provision is tested; no live-model performance or benefit claim.')
    (root/'smoke_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__': main()
