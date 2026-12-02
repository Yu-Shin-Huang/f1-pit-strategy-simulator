"""Phase 7.3 private plans and fictional profiles through the offline Pi SDK."""
from dataclasses import replace
from pathlib import Path
import json

from full_race.agent_contract import AgentConfig, request_schema, response_schema
from full_race.agent_controller import OfflineAgentController
from full_race.agent_planning import PROFILES, validate_private_plan
from full_race.agent_smoke import run_smoke
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment
from full_race.models import SelectStartingTire
from full_race.pi_transport import PiSdkTransport
from full_race.passing_report import verify_passing_replay


def run_planning_smoke(invalid_plan=False, sdk=True):
    from full_race.agent_contract import MockTransport
    config, original, old, _ = run_smoke()
    profiles = ('redbull','mercedes','ferrari')
    entries = tuple(replace(entry,display_name=PROFILES[profile]['name']) for entry,profile in zip(original.entries,profiles))
    teams = tuple(OfflineAgentController(entry.car_id,config,old[index].plan,
        (PiSdkTransport(faults={1:'invalid_plan'} if invalid_plan and index == 0 else None) if sdk else
         MockTransport({1:'invalid_plan'} if invalid_plan and index == 0 else None)),
        AgentConfig(pre_race_planning=True,profile=profile,max_calls=13,timeout_seconds=3 if sdk else .1))
        for index,(entry,profile) in enumerate(zip(entries,profiles)))
    environment = MultiCarRaceEnvironment(config,entries)
    try:
        result = MultiCarRaceRunner(environment,teams).run_to_finish()
        starts = {team.car_id:SelectStartingTire(team.records[0]['action']['set_id']) for team in teams}
        assert verify_passing_replay(config,entries,starts,environment.history).complete_race
        assert all(car.legal_finish for _,car in result.environment_result.cars)
        for team in teams:
            validate_private_plan(team.private_plan,team.car_id,starts[team.car_id].set_id,config)
            assert all(row['request']['context']['private_plan'] == team.private_plan for row in team.records[1:])
        return environment,teams
    except Exception:
        for team in teams:
            if hasattr(team.transport,'close'): team.transport.close()
        raise


def main():
    from unittest.mock import patch
    root = Path('reports/phase7_3')
    root.mkdir(parents=True,exist_ok=True)
    Path('schemas/pi_agent_v2.json').write_text(json.dumps(dict(request=request_schema(True),
        responses={stage:response_schema(stage,True) for stage in ('START','PACE','PIT')}),indent=2)+'\n')
    cases = []
    with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
        for invalid in (False,True):
            teams, other = (), ()
            try:
                environment, teams = run_planning_smoke(invalid)
                replay, other = run_planning_smoke(invalid)
                assert environment.history == replay.history
                assert tuple(team.records for team in teams) == tuple(team.records for team in other)
                name = 'invalid_plan' if invalid else 'valid'
                (root/f'{name}_decisions.json').write_text(json.dumps({team.car_id:team.records for team in teams},indent=2)+'\n')
                (root/f'{name}_plans.json').write_text(json.dumps({team.car_id:dict(profile=team.agent_config.profile,
                    name=team._team_name,private_plan=team.private_plan,fallback=team.records[0]['used_fallback']) for team in teams},indent=2)+'\n')
                cases.append(dict(case=name,laps=6,teams=3,decisions=39,
                    fallbacks=sum(row['used_fallback'] for team in teams for row in team.records),
                    private_plans_valid=True,legal_finish=True,exact_action_replay=True,fresh_controller_replay=True))
            finally:
                for team in teams+other: team.transport.close()
        assert network.call_count == 0
    report = dict(status='PASS_OFFLINE_PRE_RACE_PLANNING',protocol='pi-agent-v2',cases=cases,
                  sdk_provider='fake',api_requests=0,network_attempts=0,api_cost_usd=0,
                  plan_is_advisory=True,personalities_are_fictional=True,
                  note='No live-model strategic/personality performance claim; memory updates/payoff assistance remain later phases.')
    (root/'smoke_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__': main()
