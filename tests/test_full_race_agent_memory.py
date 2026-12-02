from copy import deepcopy
import unittest
from unittest.mock import patch

from full_race.agent_contract import AgentConfig, MockTransport, encode, validate_request
from full_race.agent_controller import OfflineAgentController
from full_race.agent_memory import mock_memory, validate_memory
from full_race.agent_memory_smoke import run_memory_smoke, audit_memory_records
from full_race.controllers import MultiCarRaceRunner
from full_race.multi_car_environment import MultiCarRaceEnvironment
from tests.test_full_race_pi_bridge import SDK_AVAILABLE


class AgentMemoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment,cls.teams = run_memory_smoke(sdk=False)
        cls.view = cls.teams[0].records[1]['request']['observation']

    def make(self, response=None, faults=None):
        class Response(MockTransport):
            def complete(self,*args,**kwargs): return encode(response)
        transport = Response() if response is not None else MockTransport(faults)
        team = OfflineAgentController('1',self.environment.config,self.teams[0].plan,transport,
                                      AgentConfig(pre_race_planning=True,memory_enabled=True,timeout_seconds=.03,
                                                  memory_max_output_tokens=4096))
        team._private_plan = self.teams[0].private_plan
        return team

    def request(self, team):
        return team._request('PACE',1,deepcopy(self.view),[dict(mode='Normal'),dict(mode='Conserve')],dict(mode='Conserve'))

    def test_valid_update_then_pit_context_and_defensive_copy(self):
        team = self.teams[0]
        pace,pit = team.records[1:3]
        self.assertEqual(pit['request']['context']['memory_summary'],pace['memory_after'])
        self.assertNotEqual(pace['memory_after'],pace['memory_before'])
        memory = team.memory; memory['intention']='MUTATED'
        self.assertNotEqual(team.memory['intention'],'MUTATED')
        self.assertEqual(audit_memory_records(team.records,'1'),team.memory)

    def test_invalid_memory_preserves_legal_action_and_old_memory(self):
        good = self.teams[0].memory
        for update in ({**good,'team_id':'OTHER'},{**good,'effective_wear_units':0},
                       {**good,'lessons':['x']*4},{**good,'intention':'x'*161},
                       {**good,'intention':'🐎'*160}):
            team = self.make(dict(mode='Normal',reason='legal',memory_update=update))
            team._memory=deepcopy(good)
            before_plan=team.private_plan
            action,_=self.request(team)
            self.assertEqual(action,dict(mode='Normal'))
            self.assertFalse(team.records[-1]['used_fallback'])
            self.assertEqual(team.records[-1]['memory_status'],'rejected')
            self.assertEqual(team.memory,good)
            self.assertEqual(team.private_plan,before_plan)

    def test_bad_actions_malformed_and_timeout_cannot_commit_memory(self):
        good=self.teams[0].memory
        team=self.make(dict(mode='Attack',reason='bad',memory_update=good))
        team._memory=deepcopy(good); team._memory['intention']='KEEP'
        self.request(team)
        self.assertEqual(team.memory['intention'],'KEEP')
        self.assertTrue(team.records[-1]['used_fallback'])
        for fault in ('malformed','timeout'):
            team=self.make(faults={1:fault}); team._memory=deepcopy(good)
            self.request(team)
            self.assertEqual(team.memory,good)
            self.assertTrue(team.records[-1]['used_fallback'])

    def test_missing_or_null_update_retains_memory(self):
        for response in (dict(mode='Normal',reason='ok'),dict(mode='Normal',reason='ok',memory_update=None)):
            team=self.make(response); team._memory=self.teams[0].memory
            before=team.memory
            self.request(team)
            self.assertEqual(team.memory,before)
            self.assertEqual(team.records[-1]['memory_status'],'unchanged')

    def test_history_size_is_bounded_across_100_decisions(self):
        team=self.make()
        for _ in range(100): self.request(team)
        sizes=[len(encode(row['request']).encode()) for row in team.records[3:]]
        self.assertEqual(len(set(sizes)),1)
        self.assertEqual(len(team.records),100)
        self.assertTrue(all(len(row['request']['recent_decisions'])<=2 for row in team.records))
        self.assertLessEqual(len(encode(team.memory).encode()),1536)

    def test_memory_owner_canary_and_request_validation(self):
        team=self.make(); team._memory=self.teams[0].memory
        team._memory['intention']='TEAM_ONE_PRIVATE_CANARY'
        self.request(team)
        self.assertIn('TEAM_ONE_PRIVATE_CANARY',encode(team.records[0]['request']))
        self.assertNotIn('TEAM_ONE_PRIVATE_CANARY',encode(self.teams[1].records))
        request=deepcopy(self.teams[1].records[1]['request'])
        request['context']['memory_summary']['team_id']='1'
        with self.assertRaises(ValueError): validate_request(request)

    def test_race_reset_clears_memory_and_revisions(self):
        teams=tuple(self.make() if i==0 else OfflineAgentController(old.car_id,self.environment.config,old.plan,
                    MockTransport(),AgentConfig(pre_race_planning=True,memory_enabled=True))
                    for i,old in enumerate(self.teams))
        for _ in range(2):
            for team in teams: team._memory={'intention':'OLD_RACE_CANARY'}
            result=MultiCarRaceRunner(MultiCarRaceEnvironment(self.environment.config,self.environment.entries),teams).run_to_finish()
            self.assertTrue(all(car.legal_finish for _,car in result.environment_result.cars))
            for team in teams:
                self.assertIsNone(team.records[0]['memory_before'])
                self.assertEqual(team.records[0]['memory_revision'],1)
                self.assertNotIn('OLD_RACE_CANARY',encode(team.records))

    def test_fault_smoke_retains_updates_and_replays(self):
        _,teams=run_memory_smoke(True,sdk=False)
        self.assertEqual(sum(row['used_fallback'] for team in teams for row in team.records),3)
        self.assertEqual(sum(row['memory_status']=='rejected' for team in teams for row in team.records),2)
        with self.assertRaises(ValueError): AgentConfig(memory_enabled=True)
        with self.assertRaises(ValueError): AgentConfig(memory_max_bytes=1537)

    @unittest.skipUnless(SDK_AVAILABLE,'installed Pi SDK required')
    def test_real_sdk_memory_smoke_has_no_network(self):
        teams=()
        try:
            with patch('socket.socket.connect',side_effect=AssertionError('network forbidden')) as network:
                _,teams=run_memory_smoke()
                self.assertEqual(network.call_count,0)
            self.assertTrue(all(row['memory_status']=='accepted' for team in teams for row in team.records))
        finally:
            for team in teams: team.transport.close()


if __name__=='__main__': unittest.main()
