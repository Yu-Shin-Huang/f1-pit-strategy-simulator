from copy import deepcopy
from types import SimpleNamespace
import unittest

from full_race.agent_checkpoint import RecoveryPaused
from full_race.agent_contract import AgentConfig
from full_race.agent_controller import OfflineAgentController
from full_race.agent_smoke import run_smoke
from full_race.provider_diagnostics import ProviderFailure
from tests.test_full_race_agent_response_recovery import Script


class AutomaticValidationFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,_,teams,_=run_smoke()
        cls.plan=teams[0].plan
        cls.observation=teams[0].records[1]['request']['observation']

    def team(self,replies,allow=True):
        transport=Script(replies)
        transport.validation_fallback_authorized=allow
        transport.recovery=SimpleNamespace(validated=lambda *_:None)
        team=OfflineAgentController('1',self.config,self.plan,transport,
            AgentConfig(response_recovery=True,max_correction_attempts=1,timeout_seconds=1))
        team.checkpoint_before_decision=lambda *_:None
        return team

    def choose(self,team):
        return team._request('PACE',1,deepcopy(self.observation),
            [dict(mode='Push'),dict(mode='Conserve')],dict(mode='Conserve'))

    def test_two_invalid_outputs_use_marked_legal_fallback_with_no_third_call(self):
        team=self.team(['{broken','{still broken'])
        self.assertEqual(self.choose(team)[0],dict(mode='Conserve'))
        self.assertEqual(len(team.transport.requests),2)
        self.assertTrue(team.records[-1]['used_fallback'])
        self.assertEqual(team.records[-1]['correction_skipped_reason'],'correction_limit_reached')

    def test_checkpoint_policy_remains_strict_without_authorization(self):
        team=self.team(['{broken','{still broken'],allow=False)
        with self.assertRaises(RecoveryPaused):self.choose(team)

    def test_provider_policy_flag_never_becomes_a_validation_fallback(self):
        team=self.team([ProviderFailure('policy flagged',dict(http_status=200))])
        with self.assertRaises(RecoveryPaused):self.choose(team)
        self.assertEqual(len(team.transport.requests),1)
        self.assertFalse(team.records)


if __name__=='__main__':unittest.main()
