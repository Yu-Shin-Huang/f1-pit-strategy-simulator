"""Phase 7.1 smoke: three mock teams, zero API/network requests, exact replay."""
from dataclasses import replace
from pathlib import Path
import json

from full_race.agent_contract import AgentConfig, MockTransport
from full_race.agent_controller import OfflineAgentController
from full_race.controllers import MultiCarRaceRunner
from full_race.game_team_examples import game_team_config
from full_race.optimizer import FullRaceOptimizer
from full_race.plan import recover_all_plans
from full_race.multi_car_environment import CarEntry, MultiCarRaceEnvironment
from full_race.models import SelectStartingTire
from full_race.passing_report import verify_passing_replay


def run_smoke(faults=False, transport_factory=None, agent_config=None):
    config = replace(game_team_config(6), race_seed=42, passing=replace(game_team_config(6).passing, seed=0),
                     background_traffic=replace(game_team_config(6).background_traffic, seed=0))
    plan = min(recover_all_plans(FullRaceOptimizer(config)).plans, key=lambda p:p.predicted_total_time)
    entries = tuple(CarEntry(str(index), f'Offline Team {index}', initial_time_offset=offset)
                    for index, offset in ((1,0), (2,1.9), (3,2.0)))
    factory = transport_factory or (lambda fault_map: MockTransport(fault_map))
    teams = tuple(OfflineAgentController(entry.car_id, config, plan,
        factory({2:'malformed',3:'illegal',4:'timeout'} if faults and entry.car_id == '1' else None),
        agent_config or AgentConfig(max_calls=13, timeout_seconds=.03)) for entry in entries)
    environment = MultiCarRaceEnvironment(config, entries)
    runner = MultiCarRaceRunner(environment, teams)
    result = runner.run_to_finish()
    starts = {team.car_id: SelectStartingTire(team.records[0]['action']['set_id']) for team in teams}
    replay = verify_passing_replay(config, entries, starts, environment.history)
    assert replay.complete_race
    assert all(car.legal_finish for _, car in result.environment_result.cars)
    assert len({id(team.records) for team in teams}) == 3
    assert len({id(team.transport) for team in teams}) == 3
    assert all(len(team.records) == 13 for team in teams)
    assert all(record.legal for record in result.decision_log)
    assert all(record['api_requests'] == 0 for team in teams for record in team.records)
    return config, environment, teams, result


def main():
    from unittest.mock import patch
    root = Path('reports/phase7_1')
    root.mkdir(parents=True, exist_ok=True)
    summaries = []
    # No transport, extension or accidental library request may open a socket.
    with patch('socket.socket.connect', side_effect=AssertionError('network forbidden in offline smoke')) as network:
        for faults in (False, True):
            config, environment, teams, result = run_smoke(faults)
            second = run_smoke(faults)
            assert environment.history == second[1].history
            assert tuple(t.records for t in teams) == tuple(t.records for t in second[2])
            name = 'faults' if faults else 'valid'
            evidence = {team.car_id:team.records for team in teams}
            (root/f'{name}_decisions.json').write_text(json.dumps(evidence, indent=2)+'\n')
            summaries.append(dict(case=name, laps=6, teams=3, decisions=39,
                fallback_decisions=sum(row['used_fallback'] for team in teams for row in team.records),
                legal_finishes=True, exact_action_replay=True, fresh_controller_replay=True,
                api_requests=0, api_cost_usd=0))
        assert network.call_count == 0
    report = dict(status='PASS', transport='offline MockTransport; not live Pi decisions',
                  cases=summaries, network_attempts=0, api_cost_usd=0,
                  live_adapter_enabled=False, personalities_and_payoff_assistance='deferred to later phases')
    (root/'smoke_report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
