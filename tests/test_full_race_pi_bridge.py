from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import os
import unittest
from unittest.mock import patch

from full_race.agent_budget import SpendingManifest, require_live_approval
from full_race.agent_contract import AgentConfig, encode, validate_request, request_schema, decode_action
from full_race.agent_smoke import run_smoke
from full_race.pi_transport import PiSdkTransport


ENV_ROOT = Path(os.environ.get('PI_ENV_ROOT', str(Path.home()/'miniforge3/envs/pi_agent')))
SDK_AVAILABLE = (ENV_ROOT/'bin/node').exists() and (ENV_ROOT/'lib/node_modules/@earendil-works/pi-coding-agent/dist/index.js').exists()


class PiContractBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = [row['request'] for row in run_smoke()[2][0].records[:3]]

    def test_strict_stage_and_context_envelopes(self):
        for request in self.requests:
            self.assertIs(validate_request(request), request)
        self.assertEqual(len(request_schema()['oneOf']), 3)
        variants = []
        for mutate in (
            lambda r:r.update(extra='PRIVATE'),
            lambda r:r['context'].update(memory_summary='not enabled yet'),
            lambda r:r['context']['team_identity'].update(id='OTHER'),
            lambda r:r['observation'].update(secret_seed=42),
            lambda r:r.update(lap=True),
            lambda r:r.update(model='another-model'),
        ):
            request = deepcopy(self.requests[1])
            mutate(request)
            variants.append(request)
        for request in variants:
            with self.assertRaises(ValueError): validate_request(request)

    def test_pit_response_cannot_change_pace(self):
        with self.assertRaises(ValueError):
            decode_action('{"destination_set_id":null,"mode":"Push","reason":"x"}',
                          'PIT',[dict(destination_set_id=None)],AgentConfig())

    def test_private_fields_and_hidden_commitments_rejected_at_bridge(self):
        race = run_smoke()
        request = deepcopy(race[2][1].records[2]['request'])
        request['observation']['visible_commitments'] = [dict(car_id='1',position=1,pits=False,destination_compound=None)]
        with self.assertRaisesRegex(ValueError,'hidden'):
            validate_request(request)
        request = deepcopy(self.requests[1])
        request['observation']['competitors'][0]['effective_wear_units'] = 'PRIVATE'
        with self.assertRaisesRegex(ValueError,'private/public'):
            validate_request(request)

    def test_manifest_cost_digest_and_no_implicit_approval(self):
        manifest = SpendingManifest(run_id='example',provider='openai',model='gpt-6-luna',teams=3,
            laps=61,max_calls=369,expected_input_tokens_per_call=1000,expected_output_tokens_per_call=150,
            max_input_tokens_per_call=4000,max_output_tokens_per_call=256,max_cost_usd=.25)
        preview = manifest.preview()
        self.assertAlmostEqual(preview['expected_cost_usd'], .064575)
        self.assertAlmostEqual(preview['maximum_token_cost_usd'], .194832)
        self.assertFalse(preview['live_dispatch_enabled'])
        self.assertNotEqual(preview['manifest_sha256'],replace(manifest,run_id='another').preview()['manifest_sha256'])
        with self.assertRaises(ValueError): replace(manifest,max_cost_usd=.01)
        with self.assertRaises(ValueError): replace(manifest,max_calls=368)
        with self.assertRaises(ValueError): replace(manifest,automatic_retries=1)
        with self.assertRaises(PermissionError): require_live_approval(approved=True,manifest=preview)
        with self.assertRaises(PermissionError): PiSdkTransport(backend='live')


@unittest.skipUnless(SDK_AVAILABLE, 'installed Pi SDK required; pure contract/budget tests still run')
class PiSdkBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = [row['request'] for row in run_smoke()[2][0].records[:3]]

    def test_three_stages_fresh_context_no_network(self):
        transport = PiSdkTransport(env_root=ENV_ROOT)
        try:
            with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
                for request in self.requests:
                    raw = transport.complete(encode(request),timeout_seconds=3,max_output_tokens=256)
                    decode_action(raw,request['stage'],request['legal_actions'],AgentConfig())
                self.assertEqual(network.call_count,0)
            self.assertEqual(len(transport.records),3)
            self.assertTrue(all(row['metadata']['fresh_context'] and row['metadata']['user_messages']==1
                                and row['metadata']['api_requests']==0 for row in transport.records))
            alien = deepcopy(self.requests[0])
            alien['team_id'] = alien['context']['team_identity']['id'] = 'OTHER'
            with self.assertRaises(ValueError): transport.complete(encode(alien),timeout_seconds=3,max_output_tokens=256)
        finally: transport.close()

    def test_timeout_kills_worker_and_next_request_recovers(self):
        transport = PiSdkTransport(env_root=ENV_ROOT,faults={1:'timeout'})
        try:
            with self.assertRaises(TimeoutError):
                transport.complete(encode(self.requests[0]),timeout_seconds=1,max_output_tokens=256)
            self.assertIsNone(transport._process)
            transport.complete(encode(self.requests[0]),timeout_seconds=3,max_output_tokens=256)
            self.assertEqual(len(transport.records),1)
        finally: transport.close()

    def test_provider_failure_and_identity_spoof(self):
        for fault in ('error','spoof','oversized'):
            with self.subTest(fault=fault):
                transport = PiSdkTransport(env_root=ENV_ROOT,faults={1:fault})
                try:
                    with self.assertRaises((RuntimeError,ValueError)):
                        transport.complete(encode(self.requests[0]),timeout_seconds=3,max_output_tokens=256)
                    self.assertIsNone(transport._process)
                finally: transport.close()

    def test_three_team_race_uses_real_sdk_fake_provider(self):
        teams = ()
        try:
            _, _, teams, _ = run_smoke(False,lambda faults:PiSdkTransport(env_root=ENV_ROOT,faults=faults),
                                       AgentConfig(max_calls=13,timeout_seconds=3))
            self.assertTrue(all(not row['used_fallback'] for team in teams for row in team.records))
            self.assertEqual(sum(len(team.transport.records) for team in teams),39)
        finally:
            for team in teams: team.transport.close()


if __name__ == '__main__':
    unittest.main()
