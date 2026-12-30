from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from full_race.agent_baseline import baseline_agent_settings
from full_race.agent_contract import AgentConfig,MockTransport,encode
from full_race.agent_smoke import run_smoke


class BaselinePromptTests(unittest.TestCase):
    def test_previous_prompt_exactly_preserved_across_all_stages(self):
        settings=replace(baseline_agent_settings(),max_calls=13,timeout_seconds=1)
        strict=replace(settings,response_recovery=False,response_recovery_instruction=True,max_correction_attempts=1)
        with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')), \
             patch('subprocess.Popen',side_effect=AssertionError('SDK forbidden')):
            _,_,old,_=run_smoke(agent_config=strict)
            _,_,new,_=run_smoke(agent_config=settings)
        for before,after in zip(old,new):
            self.assertEqual([encode(row['request']) for row in before.records],
                             [encode(row['request']) for row in after.records])
            for row in after.records:
                self.assertNotIn('Before choosing, READ',row['request']['instruction'])
                self.assertNotIn('Keep reason at most 240',row['request']['instruction'])
                self.assertIsNotNone(row['request']['context']['public_model'])
            self.assertTrue(any(row['request']['context']['payoff_forecasts'] for row in after.records))

    def test_long_explanation_repaired_without_extra_calls_or_prompt_changes(self):
        class LongReason(MockTransport):
            verified_token_usage=True
            def complete(self,request_json,**options):
                response=json.loads(super().complete(request_json,**options))
                response['reason']='x'*300
                return encode(response)
        settings=replace(baseline_agent_settings(),max_calls=13,timeout_seconds=1)
        with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')), \
             patch('subprocess.Popen',side_effect=AssertionError('SDK forbidden')):
            _,_,teams,_=run_smoke(agent_config=settings,transport_factory=lambda *_:LongReason())
        for team in teams:
            self.assertEqual(team.transport.calls,13)
            self.assertTrue(all(not row['used_fallback'] for row in team.records))
            self.assertTrue(all(not row['correction_attempted'] for row in team.records))

    def test_default_preserves_historical_and_explicit_guidance_configurations(self):
        self.assertTrue(AgentConfig().response_recovery_instruction)
        settings=baseline_agent_settings()
        self.assertFalse(settings.payoff_guidance)
        self.assertFalse(settings.response_recovery_instruction)
        self.assertEqual(settings.max_correction_attempts,0)
        with self.assertRaises(ValueError):AgentConfig(response_recovery_instruction='false')


if __name__=='__main__':unittest.main()
