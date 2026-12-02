from dataclasses import replace
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from full_race.agent_contract import AgentConfig, MockTransport, decode_action, encode
from full_race.agent_controller import OfflineAgentController, PUBLIC_RIVAL_FIELDS
from full_race.agent_smoke import run_smoke
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment


class AgentFoundationTests(unittest.TestCase):
    def test_smoke_finishes_replays_and_is_offline(self):
        with patch('socket.socket.connect', side_effect=AssertionError('network forbidden')) as network:
            _, environment, teams, _ = run_smoke()
            second = run_smoke()
            self.assertEqual(environment.history, second[1].history)
            self.assertEqual(tuple(team.records for team in teams), tuple(team.records for team in second[2]))
            self.assertTrue(all(not row['used_fallback'] for team in teams for row in team.records))
            self.assertEqual(network.call_count, 0)

    def test_faults_are_legal_and_logged(self):
        _, _, teams, _ = run_smoke(True)
        failed = [row for row in teams[0].records if row['used_fallback']]
        self.assertEqual(len(failed), 3)
        self.assertTrue(any('TimeoutError' in row['error'] for row in failed))
        self.assertTrue(any('illegal action' in row['error'] for row in failed))
        self.assertTrue(all(row['api_requests'] == 0 for row in failed))

    def test_schema_is_strict(self):
        config = AgentConfig()
        legal = [dict(mode='Normal')]
        for raw in ('[]', '{"mode":"Normal","mode":"Push","reason":"x"}',
                    '{"mode":"Normal","reason":"x","team_id":"other"}',
                    '{"mode":true,"reason":"x"}', '{"mode":"Normal","reason":NaN}',
                    '{"mode":"Push","reason":"x"}', 'x'*5000):
            with self.subTest(raw=raw[:40]), self.assertRaises((ValueError, TypeError)):
                decode_action(raw, 'PACE', legal, config)
        self.assertEqual(decode_action('{"mode":"Normal","reason":"OK"}', 'PACE', legal, config)[0], legal[0])

    def test_paid_transport_is_never_called(self):
        config, _, teams, _ = run_smoke()
        class Paid:
            paid = True
            def complete(self, *args, **kwargs):
                raise AssertionError('must not reach a paid backend')
        team = OfflineAgentController('1', config, teams[0].plan, Paid())
        action, _ = team._request('PACE', 1, teams[0].records[1]['request']['observation'], [dict(mode='Normal')], dict(mode='Normal'))
        self.assertEqual(action, dict(mode='Normal'))
        self.assertIn('PermissionError', team.records[-1]['error'])
        self.assertEqual(team._calls, 0)

    def test_budget_exhaustion_keeps_race_legal(self):
        config, environment, previous, _ = run_smoke()
        teams = tuple(OfflineAgentController(team.car_id, config, team.plan, MockTransport(),
                       AgentConfig(max_calls=1)) for team in previous)
        result = MultiCarRaceRunner(MultiCarRaceEnvironment(config, environment.entries), teams).run_to_finish()
        self.assertTrue(all(car.legal_finish for _, car in result.environment_result.cars))
        for team in teams:
            self.assertEqual(team.transport.calls, 1)
            self.assertTrue(all('budget exhausted' in row['error'] for row in team.records[1:]))

    def test_private_rival_canaries_and_host_seeds_not_serialized(self):
        _, environment, teams, _ = run_smoke()
        view = environment.observe().for_car('1')
        rivals = tuple(SimpleNamespace(**{key:getattr(rival,key) for key in PUBLIC_RIVAL_FIELDS},
                                      effective_wear_units='PRIVATE_RIVAL_CANARY',
                                      plan='PRIVATE_PLAN_CANARY', seed='PRIVATE_SEED_CANARY')
                       for rival in view.competitors)
        wire = encode(teams[0]._view(replace(view, competitors=rivals)))
        self.assertNotIn('CANARY', wire)
        decoded = json.loads(wire)
        self.assertIn('effective_wear_units', decoded['own'])
        self.assertTrue(all('effective_wear_units' not in rival for rival in decoded['competitors']))
        for team in teams:
            for row in team.records:
                self.assertEqual(row['request']['team_id'], team.car_id)
                self.assertNotIn('race_seed', encode(row['request']))
                self.assertLessEqual(len(row['request']['recent_decisions']), 2)

    def test_visibility_and_private_pace_stages(self):
        _, _, teams, _ = run_smoke()
        for team in teams:
            pace = next(row for row in team.records if row['stage'] == 'PACE')
            self.assertNotIn('visible_commitments', pace['request']['observation'])
        second = next(row for row in teams[1].records if row['stage'] == 'PIT')
        third = next(row for row in teams[2].records if row['stage'] == 'PIT')
        self.assertEqual(second['request']['observation']['visible_commitments'], [])
        self.assertEqual([item['car_id'] for item in third['request']['observation']['visible_commitments']], ['1'])
        with self.assertRaisesRegex(ValueError, 'wrong private'):
            teams[0]._view(run_smoke()[1].observe().for_car('2'))

    def test_invalid_limits(self):
        for kwargs in (dict(timeout_seconds=0), dict(timeout_seconds=float('inf')),
                       dict(max_calls=True), dict(max_output_tokens=0), dict(recent_decisions=-1)):
            with self.assertRaises(ValueError):
                AgentConfig(**kwargs)

    def test_input_and_output_caps_trigger_fallback(self):
        config, _, teams, _ = run_smoke()
        tiny = OfflineAgentController('1', config, teams[0].plan, MockTransport(),
                                      AgentConfig(max_request_bytes=1))
        legal = [dict(mode='Normal')]
        tiny._request('PACE', 1, teams[0].records[1]['request']['observation'], legal, legal[0])
        self.assertEqual(tiny.transport.calls, 0)
        self.assertIn('request byte budget', tiny.records[-1]['error'])
        class Oversized(MockTransport):
            def complete(self, *args, **kwargs):
                return 'x'*1000
        oversized = OfflineAgentController('1', config, teams[0].plan, Oversized())
        oversized._request('PACE', 1, teams[0].records[1]['request']['observation'], legal, legal[0])
        self.assertIn('output token budget', oversized.records[-1]['error'])
        self.assertTrue(oversized.records[-1]['used_fallback'])


if __name__ == '__main__':
    unittest.main()
